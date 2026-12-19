---
name: signal-handoff
description: Trim redundant boilerplate in user-owned instruction files (CLAUDE.md, AGENTS.md, OpenCode, Antigravity) and generate concise, noise-free technical context handoffs for T3 Code and coding CLIs.
---

# signal-handoff

Use this skill when the user wants to:
1. Reduce repetitive style boilerplate, unsolicited disclaimers, or unnecessary license-check rules in **user-owned** instruction files (`CLAUDE.md`, `AGENTS.md`, `.opencode/instructions.md`, `.agent/rules/direct-engineering.md`).
2. Generate a compact, fact-only technical handoff summary from a session transcript for a fresh thread in T3 Code, Claude Code, Codex, OpenCode, or Antigravity.

## Boundaries

- Only edit **user-owned** instruction files in the repo or user config directory. Never modify vendor binaries, harness internals, or built-in system prompts.
- Preserve genuine safety, security, and authorization rules. Do not strip safety constraints or rephrase disallowed requests to evade guardrails.
- Always preview changes with a diff (dry-run) before writing, and keep `.bak` backups enabled.

## Workflow

### Audit or update instruction files
```bash
signal-handoff audit --root .
signal-handoff apply --root . --remove-flagged
# After reviewing the diff:
signal-handoff apply --root . --remove-flagged --write
```

### Generate a clean technical handoff
```bash
# Offline deterministic mode (no API key needed)
signal-handoff handoff transcript.jsonl --output handoff.md

# With a cheap OpenAI-compatible model
SIGNAL_HANDOFF_API_URL=https://api.example.com/v1 \
SIGNAL_HANDOFF_MODEL=your-fast-model \
SIGNAL_HANDOFF_API_KEY=... \
signal-handoff handoff transcript.jsonl --provider openai-compat --output handoff.md

# With any local CLI summarizer
signal-handoff handoff transcript.jsonl --provider cli --cli-command "claude -p" --output handoff.md
```

Paste `handoff.md` into the new thread or pass it as context for your T3 Code handoff.
