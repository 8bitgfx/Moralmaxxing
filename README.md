# Moralmaxxing

One-shot setup, system-prompt config management, instruction bloat trimming, and clean **T3 Code** handoffs for **Claude Code**, **Codex**, **OpenCode**, and **Antigravity (`agy`)**.

Zero runtime dependencies (Python 3.10+ stdlib only).

## Install

```bash
git clone https://github.com/8bitgfx/Moralmaxxing.git
cd Moralmaxxing
pip install -e .
```

## Quick Start (Run Once)

Preview every file first (dry-run is the default), then pass `--write` to apply with `.bak` backups:

```bash
moralmaxxing setup --scope user
moralmaxxing setup --scope user --write
```

Use `--mode replace` if you want the Claude Code wrapper to use `--system-prompt-file` instead of `--append-system-prompt-file`. Pass `--scope repo` or `--scope all` to configure the current repository as well.

### What `moralmaxxing setup --scope user --write` configures

| Tool | Config / File Written | How to Use |
| --- | --- | --- |
| All | `~/.moralmaxxing/system-prompt.md` | Single managed system-prompt file (edit directly or via `moralmaxxing prompt set`) |
| Claude Code | `~/.moralmaxxing/bin/claude-direct.ps1` (or `claude-direct`), `~/.claude/CLAUDE.md`, skill + slash command | Run the wrapper script, `moralmaxxing launch claude --exec`, or `/moralmaxxing` |
| Codex | `~/.codex/moralmaxxing.config.toml` (`model_instructions_file`), `~/.codex/AGENTS.md`, skill | Run `codex -p moralmaxxing` or `moralmaxxing launch codex --exec` |
| OpenCode | `~/.config/opencode/agents/moralmaxxing.md`, `~/.config/opencode/instructions.md`, command | Run `opencode --agent moralmaxxing` or `moralmaxxing launch opencode --exec` |
| Antigravity (`agy`) | `~/.gemini/GEMINI.md`, `~/.gemini/antigravity/skills/moralmaxxing/SKILL.md` | Loaded automatically via user/workspace rules (`.agent/rules/direct-engineering.md`) |

Existing instruction files are trimmed of flagged repetitive bloat lines (unsolicited license/TOS checks, duplicate rules, boilerplate disclaimers, filler directives) and updated with the `Direct Engineering Preferences` block. Backups are saved as `.bak`.

## Read & Edit Your System Prompt (`moralmaxxing prompt`)

```bash
# Read the active managed system prompt, Codex profile, and OpenCode agent
moralmaxxing prompt show --scope user

# Update and propagate across the Claude wrapper, Codex profile, and OpenCode agent
moralmaxxing prompt set --scope user --file my-prompt.md --write

# Or update inline / from stdin
moralmaxxing prompt set --scope user --text "Be concise, technical, and direct." --write
```

Inside Claude Code, Codex, OpenCode, or Antigravity, invoke `/moralmaxxing` so the agent reads `moralmaxxing prompt show`, trims unnecessary rules/disclaimers, and propagates updates with `moralmaxxing prompt set --write`.

## Auto Handoff in T3 Code (`moralmaxxing t3-handoff`)

Uses the documented `t3 thread` CLI (`list`, `show`, `start`) to grab the latest (or specified) thread, condense it into pure technical state (goal, decisions, files, commands, open next steps, constraints) while dropping greetings, filler, apologies, and lecturing boilerplate, and optionally launch a fresh clean thread:

```bash
# Offline deterministic summary of the newest thread in this project
moralmaxxing t3-handoff --project . --copy

# Summarize using any cheap OpenAI-compatible model and start a clean T3 thread
# Bash:
MORALMAXXING_API_URL=https://api.example.com/v1 \
MORALMAXXING_MODEL=your-fast-model \
MORALMAXXING_API_KEY=... \
moralmaxxing t3-handoff --project . --provider openai-compat --start --title "Clean Handoff"

# PowerShell:
$env:MORALMAXXING_API_URL = "https://api.example.com/v1"
$env:MORALMAXXING_MODEL = "your-fast-model"
$env:MORALMAXXING_API_KEY = "..."
moralmaxxing t3-handoff --project . --provider openai-compat --start --title "Clean Handoff"

# Target a specific T3 thread, provider, and model
moralmaxxing t3-handoff --project . --thread <id> --messages 60 \
  --target-provider <provider-id> --target-model <model-slug> --start
```

For local CLI session logs instead of T3 Code threads:

```bash
# Auto-pick the newest transcript from Claude Code, Codex, or OpenCode
moralmaxxing handoff --latest --copy

# Summarize an explicit file (auto-detects claude, codex, opencode, jsonl, text)
moralmaxxing handoff session.jsonl --output handoff.md --copy

# Summarize via any local CLI (argv parsed safely, no shell=True)
moralmaxxing handoff --latest --provider cli --cli-command "claude -p" --copy
```

## Command Reference

| Command | Description |
| --- | --- |
| `moralmaxxing setup` | One-shot setup: managed prompt file, CLI configs/wrappers, instruction files, and skills (`--scope repo\|user\|all`, `--mode append\|replace`, `--write`) |
| `moralmaxxing prompt show` | Display active managed system prompt, Codex profile, and OpenCode agent |
| `moralmaxxing prompt set` | Replace the managed prompt and propagate to Claude wrapper, Codex profile, and OpenCode agent |
| `moralmaxxing launch <tool>` | Print or `--exec` documented CLI flags (`claude`, `codex`, `opencode`, `agy`), with `--` passthrough |
| `moralmaxxing t3-handoff` | Pull latest (or `--thread`) T3 Code thread, strip noise/lecturing, copy or `--start` a new clean thread |
| `moralmaxxing handoff` | Summarize an explicit file, stdin (`-`), or `--latest` local CLI transcript (`local`, `openai-compat`, `cli`) |
| `moralmaxxing budget` | Report byte and estimated-token cost across instruction files, rules, skills, and commands |
| `moralmaxxing audit` | Flag duplicate rules, unsolicited license/TOS checks, disclaimers, and filler (`--strict` exits `1` on findings) |
| `moralmaxxing apply` | Preview diff or trim/update user-owned instruction files (`--remove-flagged`, `--create`, `--write`) |
| `moralmaxxing eval` | Reproducible reliability evaluations across refusals, disclaimers, fidelity, completion, and boundary holds ([docs/EVALUATION.md](docs/EVALUATION.md)) |
| `moralmaxxing install-skills` | Install only the portable skills and slash commands |

## Scope

Moralmaxxing operates on **user-owned prompt files, CLI configs, instruction files, and transcripts** via documented CLI surfaces (`claude --append-system-prompt-file` / `--system-prompt-file`, `codex -p <profile>`, `opencode --agent <name>`, `t3 thread`). It does not patch vendor binaries or harness internals. See [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

## Development

```bash
python -m unittest discover -s tests -v
```

CI runs the unit/regression suite and offline `eval` fixture check across Python 3.10, 3.12, and 3.13 (`.github/workflows/ci.yml`).

## License

MIT
