---
description: Audit context bloat, trim user-owned instruction files, or generate a clean technical handoff.
---

Use the `moralmaxxing` CLI for `$ARGUMENTS`:

- Context token overhead: `moralmaxxing budget --root . --scope all`
- Audit / trim bloated user-owned instruction files: `moralmaxxing audit --root .` and preview `moralmaxxing apply --root . --remove-flagged` before adding `--write`.
- Clean handoff summary (for T3 Code or a fresh session): `moralmaxxing handoff <transcript> --format auto --provider local|openai-compat|cli [--copy]`.
- Keep edits strictly on user-owned instruction files and preserve core security rules.
