---
description: Audit context bloat, trim user-owned instruction files, or generate a clean technical handoff.
---

Run `moralmaxxing` for `$ARGUMENTS`:

- Inspect token overhead with `moralmaxxing budget --root . --scope all`.
- Preview instruction updates with `moralmaxxing apply --root . --remove-flagged` before adding `--write`.
- Summarize session transcripts with `moralmaxxing handoff <path-or--> [--format auto] [--copy]`.
- Edit only user-owned instruction files; do not modify vendor binaries or harness internals.
