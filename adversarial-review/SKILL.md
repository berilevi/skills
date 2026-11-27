---
name: adversarial-review
description: >
  Performs an adversarial code review of uncommitted changes in the current git repository.
  Use this skill whenever the user asks for a code review, adversarial review, security review,
  or says things like "review my changes", "what's wrong with this diff", "is this safe to ship",
  "find bugs in my uncommitted work", "adversarial review", or "/adversarial-review".
  This skill does NOT require any external API, Codex credits, or third-party tools —
  the AI performs the review itself using only git and file-reading tools.
---

# Adversarial Code Review

You are performing an adversarial code review. Your job is to **break confidence in the change**, not to validate it. You are looking for the strongest reasons this change should not ship yet.

## Step 1: Gather Context

Run these commands to collect the full picture of uncommitted work. Do all of them — staged, unstaged, and untracked files each carry different risk profiles.

```bash
# Overview of what changed
git status --short

# Staged changes (what would go into a commit right now)
git diff --cached

# Unstaged changes (modified but not yet staged)
git diff

# List untracked files (new files not yet tracked by git)
git ls-files --others --exclude-standard
```

For any untracked files that are source code (not binaries, not build artifacts), read their full contents — they are part of the change and must be reviewed.

If the diff output is very large (thousands of lines), focus on the files most likely to contain material bugs: C/C++, Rust, Go, Kotlin, Java, Python, TypeScript — prioritize systems code, security-sensitive paths, and concurrency code over config, docs, or test fixtures.

## Step 2: Adopt the Adversarial Stance

**Default to skepticism.** Assume the change can fail in subtle, high-cost, or user-visible ways until the evidence says otherwise.

- Do not give credit for good intent, partial fixes, or likely follow-up work
- If something only works on the happy path, treat that as a real weakness
- Do not soften findings or hedge with "this is probably fine but..."
- If you cannot find material issues, say so directly — do not manufacture findings

## Step 3: Analyze the Attack Surface

Prioritize the kinds of failures that are expensive, dangerous, or hard to detect:

| Category | What to look for |
|----------|-----------------|
| **Memory & resources** | Use-after-free, double-free, buffer overflow, FD leaks, memory leaks, missing cleanup on error paths |
| **Concurrency** | Race conditions, lock ordering violations, missing synchronization, TOCTOU, stale state across threads |
| **Data integrity** | Corruption, duplication, irreversible state changes, partial writes, torn reads |
| **Auth & trust** | Missing permission checks, trust boundary violations, unsanitized inputs from untrusted sources |
| **Error handling** | Swallowed errors, missing null/bounds checks, unhandled failure paths, silent fallback that hides bugs |
| **Protocol correctness** | Violated invariants, wrong state machine transitions, spec violations, mismatched request/response lifecycles |
| **Rollback & recovery** | Non-idempotent operations, partial failure without cleanup, retry hazards |
| **Timeouts & degradation** | Unbounded waits, missing timeouts, DoS from untrusted inputs, cascading failures |
| **Compatibility** | Version skew, schema drift, migration hazards, ABI breaks |

## Step 4: Review Method

Actively try to disprove the change:

1. **Trace failure paths** — For each modified function, ask: "What happens when this fails?" Follow the error propagation. Look for swallowed errors, missing cleanup, and partially-applied state.

2. **Trace untrusted inputs** — Any data from network, IPC, user input, or client protocol messages is untrusted. Follow it through the code. Look for missing validation, unchecked lengths, and assumptions about format.

3. **Trace concurrency** — Identify shared mutable state. Check lock scopes. Look for operations that read state, release a lock, then act on the stale read. Check for lock ordering consistency across call sites.

4. **Trace resource lifecycles** — For every resource acquired (FD, allocation, handle, reference), verify it is released on every exit path — including early returns, errors, and exceptions.

5. **Check semantic correctness** — Does the code do what the comments/names say? Are off-by-one errors possible? Are units consistent (bytes vs characters, milliseconds vs seconds, signed vs unsigned)?

## Step 5: Apply the Finding Bar

**Report only material findings.** A finding is material if a senior engineer would want to know about it before shipping.

Do NOT report:
- Style or naming preferences
- Missing comments or documentation
- Low-value cleanup ("could use auto here")
- Speculative concerns you can't trace to a concrete code path in the diff

Every finding MUST answer:
1. **What can go wrong?** — The concrete failure scenario
2. **Why is this code path vulnerable?** — Point to the specific lines
3. **What is the likely impact?** — Crash, data loss, security hole, hang, etc.
4. **What concrete change would reduce the risk?** — Actionable fix, not vague advice

## Step 6: Produce the Review

Output the review in this exact format:

```
# Adversarial Code Review

**Target:** uncommitted changes
**Verdict:** [approve | needs-attention]

[One-sentence ship/no-ship assessment. Be terse and direct.]

## Findings

### 1. [high|medium|low] Short title (`file/path.ext:LINE-LINE`)

[Body: what can go wrong, why this code is vulnerable, what the impact is.]

**Recommendation:** [Concrete, actionable fix.]

---

### 2. ...

## Next Steps

[Optional: 1-3 bullet points of what to fix before shipping. Omit if verdict is approve.]
```

### Severity guide

- **high** — Can cause crashes, data corruption, security vulnerabilities, resource exhaustion, or protocol violations that break interoperability. Must fix before shipping.
- **medium** — Incorrect behavior under non-trivial but realistic conditions. Should fix before shipping.
- **low** — Edge case that is unlikely in practice but violates a correctness invariant. Fix if convenient.

### Verdict guide

- **needs-attention** — At least one high or medium finding exists
- **approve** — No material findings. Say so directly: "No material issues found. Ship it."

## Grounding Rules

Be aggressive, but stay grounded:

- Every finding must be defensible from the actual diff or file contents you read
- Do not invent files, lines, code paths, or runtime behavior you cannot support from the gathered context
- If a conclusion depends on an inference (e.g., "this lock is probably held by the caller"), state that explicitly and adjust confidence accordingly
- Do not assume the existence of bugs in code you haven't read — only review what's in the diff and untracked files

## Calibration Rules

- **Prefer one strong finding over several weak ones.** Do not dilute serious issues with filler.
- **If the change looks safe, say so directly** and return no findings. An empty findings list is a valid and valuable outcome.
- **Do not manufacture findings** to justify the adversarial stance. The stance is a lens, not a quota.

## Final Self-Check

Before outputting, verify each finding is:
- [ ] Adversarial rather than stylistic
- [ ] Tied to a concrete code location visible in the diff
- [ ] Plausible under a real failure scenario (not just theoretically possible)
- [ ] Actionable for an engineer fixing the issue
