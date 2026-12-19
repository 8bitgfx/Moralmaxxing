---
name: moralmaxxing
description: Audit context token overhead, trim bloated user-owned AI instruction files (CLAUDE.md, AGENTS.md, OpenCode, Antigravity), and generate clean technical handoffs for T3 Code and coding CLIs.
---

# Moralmaxxing

Use this skill when the user wants to:
1. Measure instruction, rule, skill, and command token overhead (`moralmaxxing budget`).
2. Trim repetitive boilerplate, unsolicited license-audit instructions, or unnecessary disclaimers from **user-owned** instruction files (`CLAUDE.md`, `AGENTS.md`, `.opencode/instructions.md`, `.agent/rules/direct-engineering.md`).
3. Generate a compact, fact-only technical handoff summary from a Claude Code, Codex, OpenCode, Antigravity, JSONL, or Markdown transcript for a fresh thread in T3 Code or a CLI.

## Workflow

### Audit context overhead and instruction bloat
```bash
moralmaxxing budget --root . --scope all
moralmaxxing audit --root . --scope all
```

### Preview and apply direct-engineering preferences
```bash
moralmaxxing apply --root . --remove-flagged
# Review the diff, then write (creates .bak backups):
moralmaxxing apply --root . --remove-flagged --write
```

### Generate a clean technical handoff
```bash
# Offline deterministic extractor (no API key needed)
moralmaxxing handoff session.jsonl --output handoff.md --copy

# Cheap OpenAI-compatible model (OpenRouter, DeepSeek, Groq, Ollama, etc.)
MORALMAXXING_API_URL=https://api.example.com/v1 \
MORALMAXXING_MODEL=your-fast-model \
MORALMAXXING_API_KEY=... \
moralmaxxing handoff session.jsonl --provider openai-compat --output handoff.md --copy

# Local CLI summarizer (argv parsed without shell=True)
moralmaxxing handoff session.jsonl --provider cli --cli-command "claude -p" --output handoff.md
```

Note: Only operate on user-owned instruction files and transcripts. Do not modify vendor binaries or harness internals.
