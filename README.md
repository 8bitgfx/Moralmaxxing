# signal-handoff

A lightweight, zero-dependency CLI and portable skill set for:

1. **Trimming repetitive boilerplate in user-owned AI instruction files** (`CLAUDE.md`, `AGENTS.md`, `.opencode/instructions.md`, `.agent/rules/direct-engineering.md`) — removing duplicate rules, unsolicited disclaimer rules, and unnecessary license-check nagging, and maintaining a concise `Direct Engineering Preferences` block.
2. **Generating clean technical context handoffs** for **T3 Code**, **Claude Code**, **Codex**, **OpenCode**, and **Antigravity (`agy`)** — summarizing plain text, Markdown, or JSONL transcripts into a compact Markdown brief using either the built-in offline extractor, any cheap OpenAI-compatible API model, or any local CLI.

## Scope & Boundaries

This tool is designed for **reducing communication friction and context bloat on benign, authorized engineering work** — not for bypassing guardrails:

- Only edits **user-owned** instruction files inside your repo or personal config directory (never vendor binaries, harness internals, or built-in system prompts).
- Does **not** remove or weaken security, safety, or authorization rules. Protected lines mentioning security, credentials, permissions, or authorization are never flagged for removal.
- Handoff summarization drops greetings, filler prose, and repetitive chatter while preserving genuine safety, security, and authorization constraints. It does not rewrite or disguise disallowed requests.
- `apply` and `install-skills` default to **dry-run** with unified diffs and create `.bak` backups when `--write` is passed.

## Quick Start

Requires Python 3.10+ (stdlib only, no runtime dependencies).

```bash
pip install -e .
```

### 1. Audit user-owned instruction files

```bash
signal-handoff audit --root .
signal-handoff audit --scope all --tools claude,codex,opencode,agy
```

### 2. Preview and apply direct-engineering preferences

```bash
# Dry run (default): prints unified diff only
signal-handoff apply --root . --remove-flagged

# Apply changes (writes .bak backups)
signal-handoff apply --root . --remove-flagged --write

# Create missing repo instruction files too
signal-handoff apply --root . --create --write
```

### 3. Generate a clean context handoff

```bash
# Default: deterministic offline extractor (no API key required)
signal-handoff handoff session.jsonl --output handoff.md

# Or pipe from stdin
type session.jsonl | signal-handoff handoff -

# Cheap OpenAI-compatible model
SIGNAL_HANDOFF_API_URL=https://api.example.com/v1 \
SIGNAL_HANDOFF_MODEL=your-fast-model \
SIGNAL_HANDOFF_API_KEY=... \
signal-handoff handoff session.jsonl --provider openai-compat --output handoff.md

# Local CLI summarizer (argv parsed safely, no shell=True)
signal-handoff handoff session.jsonl --provider cli --cli-command "claude -p" --output handoff.md
```

### 4. Install portable skills & commands

```bash
# Preview repo-local installs for Claude Code, Codex, OpenCode, and Antigravity
signal-handoff install-skills --root .

# Write them
signal-handoff install-skills --root . --write

# Or install into your user config directories
signal-handoff install-skills --scope user --write
```

## Supported Targets

| Tool | Repo instruction file | User instruction file | Installed skill/command |
| --- | --- | --- | --- |
| Claude Code | `CLAUDE.md` | `~/.claude/CLAUDE.md` | `.claude/skills/signal-handoff/SKILL.md`, `.claude/commands/signal-handoff.md` |
| Codex | `AGENTS.md` | `~/.codex/AGENTS.md` | `.codex/skills/signal-handoff/SKILL.md` |
| OpenCode | `.opencode/instructions.md` | `~/.config/opencode/instructions.md` | `.opencode/commands/signal-handoff.md` |
| Antigravity (`agy`) | `.agent/rules/direct-engineering.md` | `~/.gemini/GEMINI.md` | `.agent/skills/signal-handoff/SKILL.md` |

## Development & Tests

```bash
python -m unittest discover -s tests -v
```

## License

MIT
