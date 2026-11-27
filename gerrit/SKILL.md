---
name: gerrit
description: >
  Automates pushing code changes to Gerrit for review, handling commit message formatting,
  hook setup, and the push itself. Use this skill whenever the user says "gerrit push",
  "push to gerrit", "raise a gerrit", "gerrit review", "submit for review", "create a review",
  or any variation of pushing code for Gerrit code review. Also trigger when the user mentions
  uploading changes to gerrit.teamccp.com or pushing to refs/for/. Use proactively when the
  user has staged or unstaged changes and mentions Gerrit in any context.
version: 1.0.0
---

# Gerrit Push Skill

Automates the full workflow of pushing a commit to Gerrit for code review, including
commit message formatting that satisfies Gerrit's server-side validation hooks.

## Why This Skill Exists

Gerrit at gerrit.teamccp.com enforces a strict commit message format. Commits missing
required fields (Signed-off-by, Test Procedure, Reason for change, Risks, Priority)
are rejected at push time. This skill ensures the commit is properly formatted on the
first attempt, saving the user from repeated rejections.

## Workflow

Follow these steps in order. Use `AskUserQuestion` for gathering input — batch
questions together where it makes sense to keep the interaction snappy.

### Step 1: Assess the Situation

Run these in parallel:

```bash
git status
git diff --stat
git diff --cached --stat
git remote -v
git config user.name
git config user.email
git branch --show-current
```

From the output, determine:
- **What changed**: modified files, untracked files, staged vs unstaged
- **Gerrit remote name**: look for a remote URL containing `gerrit` (e.g., `rdkgerrit`).
  Do NOT assume the remote is called "origin" — it often isn't.
- **Current branch**: needed as the default push target
- **User identity**: for the Signed-off-by line

If there are no changes to commit, tell the user and stop.

### Step 2: Ensure the Commit-msg Hook

Check if `.git/hooks/commit-msg` exists and contains "Change-Id". If missing or not
a Gerrit hook, fetch it:

```bash
scp -p -P 29418 gerrit.teamccp.com:hooks/commit-msg .git/hooks/
```

The hook auto-appends a `Change-Id` trailer, which Gerrit requires to track patch sets.

### Step 3: Gather Commit Details

Ask the user for these fields using `AskUserQuestion`. Batch them into 1-2 questions
to minimize back-and-forth:

| Field | Example | Notes |
|-------|---------|-------|
| **Target branch** | *(current branch)* | Default to current branch |
| **Jira ticket ID** | `RDKB-12345` | Format: `PROJECT-NUMBER` |
| **One-line summary** | `Fix struct rename in dhcp-mgr` | Keep under 50 chars if possible |
| **Reason for change** | Why the change is needed | |
| **Test procedure** | How to verify it works | |
| **Risks** | Side effects or considerations | Default: `None` |
| **Priority** | `P0` / `P1` / `P2` | P0=high, P1=medium, P2=low |

If the conversation already contains this information (e.g., the user provided a ticket
ID earlier, or the diff makes the reason obvious), pre-fill those fields and just confirm
with the user rather than asking again.

### Step 4: Stage and Commit

Stage the changed files (be specific — don't use `git add .`):

```bash
git add <specific-files>
```

Commit using a HEREDOC to preserve formatting. The message MUST follow this exact structure:

```
<TICKET> : <summary>

Reason for change: <reason>
Test Procedure: <test procedure>
Risks: <risks>
Priority: <priority>
Signed-off-by: <user.name> <<user.email>>
```

Example commit command:

```bash
git commit -m "$(cat <<'EOF'
RDKB-12345 : Fix ipc_mapt_data_t renamed to ipc_map_data_t

Reason for change: Upstream struct rename broke the build.
Test Procedure: Build the recipe and verify compilation.
Risks: None
Priority: P1
Signed-off-by: Beri Levi <beri.levi@sky.uk>
EOF
)"
```

After committing, verify the Change-Id was appended:

```bash
git log --format="%B" -1
```

### Step 5: Handle Branch

If the user is on a detached HEAD or wrong branch, checkout or create a local tracking
branch for the target:

```bash
git checkout -b <branch> <remote>/<branch>
```

The changes will carry over from the detached state.

### Step 6: Push to Gerrit

Push using the detected remote name and target branch:

```bash
git push <remote> HEAD:refs/for/<branch>
```

### Step 7: Report the Result

- On **success**: extract and display the Gerrit review URL from the push output
  (look for `https://gerrit.teamccp.com/NNNNNN` in the remote response).
  Report any warnings (e.g., subject length) as informational.
- On **rejection**: read the error message, fix the issue (usually a missing field),
  amend the commit, and retry the push. Common rejections:
  - Missing `Signed-off-by` → add it
  - Missing `Reason for change` / `Test Procedure` / `Risks` / `Priority` → add them
  - Wrong remote name → detect the correct one from `git remote -v`

## Important Notes

- **Line length**: keep commit message lines under 72 characters where possible.
  Gerrit warns on long lines but won't reject.
- **Change-Id**: never manually add one — the hook handles it.
- **Amending**: if you need to fix a commit message after the initial commit, use
  `git commit --amend` to preserve the Change-Id for the same Gerrit review.
- **Multiple remotes**: if multiple remotes exist, prefer the one with `gerrit` in
  the URL. If ambiguous, ask the user.
