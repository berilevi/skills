---
name: bitbake
description: Use for ANY task involving Yocto/RDK/bitbake — building, cleaning, debugging build errors, fixing recipe failures, investigating build logs, editing .bb/.bbappend/.bbclass/.inc files, or working in a directory with meta-* layers or build-* directories. Also applies when the user mentions recipe names, image names, DISTRO_FEATURES, PACKAGECONFIG, or any OE/Yocto concept.
version: 1.1.0
---

# Bitbake Skill for RDK/Yocto Builds

This skill covers **all** bitbake/Yocto/RDK work — not just running builds.

## When This Skill Applies

Invoke this skill when the user's request involves ANY of:

### Building & Cleaning
- Building recipes or images ("build X", "bitbake X", "compile X", "rebuild X")
- Cleaning recipes ("clean X", "cleanall X", "cleansstate X")

### Debugging & Fixing Build Failures
- Fixing build errors ("fix build errors", "build failed", "fix bitbake")
- Investigating build logs or task failures (do_compile, do_configure, do_install, etc.)
- QA errors (unknown-configure-option, invalid-packageconfig, etc.)
- Dependency issues, missing packages, sstate problems

### Recipe & Layer Editing
- Editing .bb, .bbappend, .bbclass, .inc, or .conf files
- Modifying EXTRA_OECONF, PACKAGECONFIG, DISTRO_FEATURES, SRC_URI, etc.
- Adding/removing patches, changing recipe metadata

### Environment Clues (use even if user doesn't say "bitbake")
- Working directory contains `meta-*` layers or `build-*` directories
- User mentions recipe names, image names (e.g., "comcast-broadband-dev-image")
- User references Yocto/OE/RDK concepts (layers, recipes, bbappend, sstate, etc.)

## How to Use

### Running bitbake commands
Use the bitbake script for any bitbake execution:

```bash
~/.claude/skills/bitbake/bitbake.sh <recipe-name> [bitbake-options]
```

**Build a recipe:**
```bash
~/.claude/skills/bitbake/bitbake.sh json-hal-server-voice
```

**Clean a recipe:**
```bash
~/.claude/skills/bitbake/bitbake.sh json-hal-server-voice -c cleanall
```

**Show recipe environment:**
```bash
~/.claude/skills/bitbake/bitbake.sh json-hal-server-voice -e
```

### Debugging build failures workflow

When the user asks to fix build errors:

1. **Find the error** — check `build-*/tmp/log/cooker/*/console-latest.log` for ERROR lines
2. **Read the task log** — the console log usually gives the path to the failing task's log file
3. **Identify root cause** — read the task log (e.g., `log.do_configure.*`, `log.do_compile.*`)
4. **Find the recipe** — use `find` or `glob` for `.bb` and `.bbappend` files for the failing recipe
5. **Fix the recipe** — edit the `.bb` or `.bbappend` file
6. **Clean & rebuild** — use `~/.claude/skills/bitbake/bitbake.sh <recipe> -c cleanall` then build again
7. **Verify full image** — rebuild the full image to confirm no cascading failures

## What the Script Does Automatically

1. **Detects project root** by searching for `.repo`, `build-*/conf/bblayers.conf`, `meta-*/conf/layer.conf`
2. **Finds build directory** automatically
3. **Runs in Docker container** using rdk-kirkstone
4. **Sources environment** automatically
5. **Executes bitbake** with all provided arguments

## Script Location

~/.claude/skills/bitbake/bitbake.sh
