#!/bin/bash
# Claude Code Skill: bitbake
# Description: Run bitbake commands in Docker with automatic environment setup
# Usage: /bitbake <recipe-name> [options]

BITBAKE_ARGS="$@"

# Find Yocto/RDK project root using standard markers
find_project_root() {
    # First, check if we're running in VS Code and have a workspace root
    if [ -n "$VSCODE_WORKSPACE_FOLDER" ]; then
        # Verify it looks like a Yocto/RDK project
        if [ -d "$VSCODE_WORKSPACE_FOLDER/.repo" ] || \
           ls "$VSCODE_WORKSPACE_FOLDER"/build-*/conf/bblayers.conf &>/dev/null 2>&1 || \
           ls "$VSCODE_WORKSPACE_FOLDER"/meta-*/conf/layer.conf &>/dev/null 2>&1; then
            echo "$VSCODE_WORKSPACE_FOLDER"
            return 0
        fi
    fi

    # Fall back to walking up from current directory
    local dir="$PWD"
    while [ "$dir" != "/" ]; do
        # Check for .repo directory (RDK/Android repo tool)
        if [ -d "$dir/.repo" ]; then
            echo "$dir"
            return 0
        fi
        # Check for build directory with bblayers.conf (Yocto standard)
        if ls "$dir"/build-*/conf/bblayers.conf &>/dev/null 2>&1; then
            echo "$dir"
            return 0
        fi
        # Check for meta layers (generic Yocto)
        if ls "$dir"/meta-*/conf/layer.conf &>/dev/null 2>&1; then
            echo "$dir"
            return 0
        fi
        dir=$(dirname "$dir")
    done
    return 1
}

# Find build directory (folder starting with "build-")
find_build_dir() {
    local dir="$1"
    # Look for directories starting with "build-"
    local build_dir=$(find "$dir" -maxdepth 1 -type d -name "build-*" | head -1)
    if [ -n "$build_dir" ]; then
        basename "$build_dir"
    else
        echo ""
    fi
}

# Auto-detect source command
detect_source_cmd() {
    local project_root="$1"
    local build_dir="$2"

    # Check for common RDK setup scripts
    if [ -f "$project_root/meta-rdk/setup-environment" ]; then
        echo "source meta-rdk/setup-environment $build_dir"
    elif [ -f "$project_root/meta-cmf/setup-environment" ]; then
        echo "source meta-cmf/setup-environment $build_dir"
    elif [ -f "$project_root/oe-init-build-env" ]; then
        echo "source oe-init-build-env $build_dir"
    else
        # Fallback default
        echo "source meta-rdk/setup-environment $build_dir"
    fi
}

# Detect project root
PROJECT_ROOT=$(find_project_root)

if [ -z "$PROJECT_ROOT" ]; then
    echo "Error: Could not find Yocto/RDK project root!"
    echo "Searched for: .repo directory, build-*/conf/bblayers.conf, or meta-*/conf/layer.conf"
    echo ""
    echo "Please run this command from within a Yocto/RDK project directory."
    exit 1
fi

# Change to project root
cd "$PROJECT_ROOT"

# Auto-detect everything
BUILD_DIR=$(find_build_dir "$PROJECT_ROOT")
if [ -z "$BUILD_DIR" ]; then
    echo "Error: Could not find build directory (build-*) in $PROJECT_ROOT"
    exit 1
fi

DOCKER_IMAGE="rdk-kirkstone"
SOURCE_CMD=$(detect_source_cmd "$PROJECT_ROOT" "$BUILD_DIR")

if [ -z "$BITBAKE_ARGS" ]; then
    echo "Usage: /bitbake <recipe-name> [options]"
    echo "Example: /bitbake json-hal-server-voice"
    echo ""
    echo "Auto-detected configuration:"
    echo "  Project Root: $PROJECT_ROOT"
    echo "  Build Dir: $BUILD_DIR"
    echo "  Docker Image: $DOCKER_IMAGE"
    echo "  Source Cmd: $SOURCE_CMD"
    exit 1
fi

echo "Starting Docker container and running bitbake $BITBAKE_ARGS..."
echo "================================================"
echo "Project Root: $PROJECT_ROOT"
echo "Docker Image: $DOCKER_IMAGE"
echo "Source Command: $SOURCE_CMD"
echo ""

# Create a temporary script to run inside Docker
TMP_SCRIPT=$(mktemp)
cat > "$TMP_SCRIPT" << SCRIPTEOF
# --- Workaround: the container ships git 2.25.1, which fatally rejects
# 'gpg.format = ssh' from the host ~/.gitconfig (error: unsupported value for
# gpg.format: ssh). This breaks git-using tasks like Yocto's
# create_source_date_epoch_stamp (do_unpack). Redirect HOME to a mirror dir with
# a sanitized .gitconfig (ssh signing line stripped) while symlinking all other
# dotfiles (incl. ~/.ssh and url.insteadOf rewrites) so fetching still works.
if [ -f "\$HOME/.gitconfig" ] && grep -qiE '^[[:space:]]*format[[:space:]]*=[[:space:]]*ssh[[:space:]]*\$' "\$HOME/.gitconfig"; then
  _REALHOME="\$HOME"
  _SANHOME="\$PWD/.docker-git-home"
  rm -rf "\$_SANHOME"; mkdir -p "\$_SANHOME"
  for _e in "\$_REALHOME"/.[!.]* "\$_REALHOME"/*; do
    [ -e "\$_e" ] || continue
    ln -sfn "\$_e" "\$_SANHOME/\$(basename "\$_e")"
  done
  rm -f "\$_SANHOME/.gitconfig"
  sed -E '/^[[:space:]]*format[[:space:]]*=[[:space:]]*ssh[[:space:]]*\$/d' "\$_REALHOME/.gitconfig" > "\$_SANHOME/.gitconfig"
  export HOME="\$_SANHOME"
fi
$SOURCE_CMD
bitbake $BITBAKE_ARGS
exit
SCRIPTEOF

# Copy script to a location accessible by Docker and run it
SCRIPT_NAME=".bitbake-run-$$.sh"
cp "$TMP_SCRIPT" "$SCRIPT_NAME"
chmod +x "$SCRIPT_NAME"

# Run the script in Docker
# Suppress harmless chown errors from sc cleanup (chown /dev/pts/0 may fail in containerized environments)
sc docker run "$DOCKER_IMAGE" /bin/bash "$SCRIPT_NAME" 2> >(grep -v "chown: cannot access '/dev/pts" >&2)

# Cleanup
rm -f "$TMP_SCRIPT" "$SCRIPT_NAME"
