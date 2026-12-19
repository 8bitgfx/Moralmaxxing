---
description: Audit user-owned instruction files or generate a clean technical context handoff.
---

Use the `signal-handoff` CLI on the user's request (`$ARGUMENTS`):

- To audit or trim redundant style boilerplate in user-owned instruction files (`CLAUDE.md`, `AGENTS.md`, `.opencode/instructions.md`, `.agent/rules/direct-engineering.md`): run `signal-handoff audit` and preview `signal-handoff apply` before adding `--write`.
- To create a compact handoff summary for a fresh session or T3 Code: run `signal-handoff handoff <transcript> --provider local|openai-compat|cli`.
- Never modify vendor/harness internals or remove genuine safety, security, or authorization rules.
