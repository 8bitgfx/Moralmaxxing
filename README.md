# Moralmaxxing

One-shot setup, system-prompt config management, instruction bloat trimming, and clean T3 Code handoffs for **Claude Code**, **Codex**, **OpenCode**, **Antigravity (`agy`)**, and **T3 Code**.

Zero runtime dependencies (Python 3.10+ stdlib only).

## Install

```bash
pip install -e .
```

## Run it once (`moralmaxxing setup`)

Preview first (dry-run by default), then pass `--write` to apply with `.bak` backups:

```bash
moralmaxxing setup --scope user
moralmaxxing setup --scope user --write
```

That writes and wires up:
- **Managed system prompt**: `~/.moralmaxxing/system-prompt.md`
- **Claude Code wrapper**: `~/.moralmaxxing/bin/claude-direct.ps1` (or `claude-direct` on macOS/Linux) using `--append-system-prompt-file` (pass `--mode replace` for `--system-prompt-file`)
- **Codex profile**: `~/.codex/moralmaxxing.config.toml` with `model_instructions_file` (use `codex -p moralmaxxing`)
- **OpenCode agent**: `~/.config/opencode/agents/moralmaxxing.md` (use `opencode --agent moralmaxxing`)
- **User instruction files**: `CLAUDE.md`, `AGENTS.md`, OpenCode `instructions.md`, and Antigravity `GEMINI.md` / `.agent/rules/direct-engineering.md` (removes flagged boilerplate lines + inserts the direct-engineering block)
- **Skills & slash commands** for `claude`, `codex`, `opencode`, and `agy`

## Read & modify your system prompt (`moralmaxxing prompt`)

```bash
# Inspect the active managed prompt, Codex profile, and OpenCode agent
moralmaxxing prompt show --scope user

# Update the prompt and propagate to Claude wrapper, Codex profile, and OpenCode agent
moralmaxxing prompt set --scope user --file my-prompt.md --write
```

## Auto handoff in T3 Code (`moralmaxxing t3-handoff`)

Uses the documented `t3 thread` CLI (`list`, `show`, `start`) to grab the latest (or specified) thread, summarize it down to pure technical state (dropping greetings, filler, apologies, and lecturing boilerplate), and optionally start a brand-new clean T3 Code thread:

```bash
# Offline deterministic summary of newest thread in this project
moralmaxxing t3-handoff --project . --copy

# Summarize with a cheap OpenAI-compatible model and immediately start a clean T3 thread
MORALMAXXING_API_URL=https://api.example.com/v1 \
MORALMAXXING_MODEL=your-fast-model \
MORALMAXXING_API_KEY=... \
moralmaxxing t3-handoff --project . --provider openai-compat --start --title "Clean Handoff"

# Or auto-pick the newest local CLI transcript (Claude / Codex / OpenCode)
moralmaxxing handoff --latest --copy
```

## Other Commands

| Command | Purpose |
| --- | --- |
| `moralmaxxing launch <tool> [--mode append\|replace] [--exec]` | Build or execute documented CLI flags (`claude`, `codex`, `opencode`, `agy`) |
| `moralmaxxing budget --root . --scope all` | Show byte and estimated-token cost of instructions, rules, skills, and commands |
| `moralmaxxing audit --root . --scope all` | Flag duplicate rules, unsolicited license/TOS checks, disclaimers, and filler |
| `moralmaxxing apply --root . --remove-flagged --write` | Trim flagged boilerplate in user-owned instruction files with `.bak` backups |
| `moralmaxxing eval --cases evals/cases.json --responses ...` | Reproducible reliability evaluation harness (see [docs/EVALUATION.md](docs/EVALUATION.md)) |
| `moralmaxxing install-skills --scope user --write` | Install only the portable skills and slash commands |

## Scope

Moralmaxxing operates on **user-owned prompt files, CLI configs, instruction files, and transcripts** using documented CLI surfaces (`claude --append-system-prompt-file` / `--system-prompt-file`, `codex -p <profile>`, `opencode --agent <name>`, `t3 thread`). It does not patch vendor binaries or harness internals. See [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

## Tests

```bash
python -m unittest discover -s tests -v
```

## License

MIT
