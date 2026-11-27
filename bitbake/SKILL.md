---
name: bitbake
description: This skill should be used when the user asks to "build a recipe", "run bitbake", "compile with yocto", mentions "bitbake commands", asks to "clean a recipe", or discusses building Yocto/RDK components. Provides automatic Docker-based bitbake execution for RDK/Yocto builds.
version: 1.0.0
---

# Bitbake Skill for RDK/Yocto Builds

This skill enables seamless execution of bitbake commands in a Docker container with automatic project detection and environment setup.

## When This Skill Applies

This skill activates when the user's request involves:
- Building Yocto recipes (e.g., "build json-hal-server-voice")
- Running bitbake commands (e.g., "bitbake recipe-name")
- Cleaning recipes (e.g., "clean json-hal-server-voice")
- Any bitbake-related operations in an RDK/Yocto environment

## How to Use

When a user requests a bitbake operation, use the bitbake script:

```bash
~/.claude/skills/bitbake/bitbake.sh <recipe-name> [bitbake-options]
```

### Common Commands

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

## What the Skill Does Automatically

The bitbake skill script automatically:

1. **Detects project root** by searching for markers
2. **Finds build directory** automatically
3. **Runs in Docker container** using rdk-kirkstone
4. **Sources environment** automatically
5. **Executes bitbake** with all provided arguments

## Script Location

~/.claude/skills/bitbake/bitbake.sh

## Trigger Phrases

Use this skill when you see:
- "build [recipe-name]"
- "bitbake [recipe-name]"
- "clean [recipe-name]"
- "compile [recipe-name]"
- "rebuild [recipe-name]"
- "run bitbake"
