---
description: Read/update user-owned system prompts across CLIs, run one-shot setup, or perform a clean T3 Code handoff.
---

Use `moralmaxxing` for `$ARGUMENTS`:

1. Read active system prompt configs: `moralmaxxing prompt show --scope user` (and `moralmaxxing audit --root . --scope all`).
2. Update and propagate a direct system prompt across Claude Code wrapper, Codex profile, and OpenCode agent: `moralmaxxing prompt set --scope user --file <path> --write` (or one-shot `moralmaxxing setup --scope user --write`).
3. Launch with documented CLI flags: `moralmaxxing launch claude|codex|opencode [--mode append|replace] [--exec]`.
4. Clean automatic T3 Code handoff: `moralmaxxing t3-handoff --project . [--provider local|openai-compat|cli] [--start] [--copy]`.
5. Latest local CLI transcript handoff: `moralmaxxing handoff --latest [--copy]`.
