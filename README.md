# Moralmaxxing

Better agent behavior. Cleaner context. Less friction. More engineering.

One-shot, **reversible** setup for customizing **Claude Code**, **Codex**, **OpenCode**, and **Antigravity (`agy`)** through their documented persistent configs, plus clean **T3 Code** provider-switching handoffs.

Zero runtime dependencies (Python 3.10+ stdlib only).

## Install

```bash
git clone https://github.com/8bitgfx/Moralmaxxing.git
cd Moralmaxxing
pip install -e .
```

## Quick Start

```bash
# 1. Check detected CLIs, config path, and install status
moralmaxxing status --scope user

# 2. Preview every change (dry-run by default)
moralmaxxing setup --scope user

# 3. Apply persistently (saves .bak backups + manifest.json)
moralmaxxing setup --scope user --write

# Reverse every change later (restores backups & settings.json keys, removes created files)
moralmaxxing uninstall --scope user --write
```

`setup` automatically detects installed CLIs and config directories (override with `--tools claude,codex,opencode,agy`) and creates a single editable config at `~/.moralmaxxing/config.json` with shared `base_principles` and per-provider `extra_rules`.

### What `moralmaxxing setup --scope user --write` configures

| Provider | Persistent Mechanism | How to Use |
| --- | --- | --- |
| All | `~/.moralmaxxing/config.json`, `~/.moralmaxxing/system-prompt.md`, `~/.moralmaxxing/prompts/<tool>.md` | Edit once; re-run `moralmaxxing setup --scope user --write` |
| Claude Code | `~/.moralmaxxing/bin/claude-direct(.ps1)` (`--system-prompt-file` + `--exclude-dynamic-system-prompt-sections`), `~/.claude/output-styles/moralmaxxing.md` (`keep-coding-instructions: false`), `~/.claude/CLAUDE.md`, skill + command | Replaces Claude's default prompt via wrapper or `moralmaxxing launch claude --exec` (~123 tok). Set `persist_output_style: true` in `config.json` to persist `outputStyle` in `settings.json`. |
| Codex | `~/.codex/moralmaxxing.config.toml` (`model_instructions_file`), `~/.codex/AGENTS.md`, skill | Run `codex -p moralmaxxing` to replace Codex's built-in base instructions (~125 tok). Set `config_mode: "developer_instructions"` to append instead. |
| OpenCode | `~/.config/opencode/agents/moralmaxxing.md` (`mode: primary`), `~/.config/opencode/AGENTS.md`, command | Run `opencode --agent moralmaxxing` to replace the agent prompt body (~120 tok). |
| Antigravity (`agy`) | `~/.gemini/GEMINI.md`, `~/.gemini/antigravity/skills/moralmaxxing/SKILL.md` | Lean rules block (~128 tok) loaded automatically via user/workspace rules (`.agent/rules/direct-engineering.md`). |

See [docs/PROVIDERS.md](docs/PROVIDERS.md) for provider-specific findings and config keys.

## Clean Handoffs & Provider Switching in T3 Code

When one model gets stuck, argumentative, or bloated, transfer the engineering state cleanly to another provider via the documented `t3 thread` CLI (`list`, `show`, `start`):

```bash
# Offline summary of a project's newest T3 thread
moralmaxxing t3-handoff --project . --copy

# Switch from e.g. Claude -> Codex using a cheap summarizer model
MORALMAXXING_API_URL=https://api.example.com/v1 \
MORALMAXXING_MODEL=your-fast-model \
MORALMAXXING_API_KEY=... \
moralmaxxing t3-handoff --project . --provider openai-compat \
  --target-provider codex --target-model gpt-5-codex --start --title "Clean Handoff"

# Or auto-pick the newest local CLI transcript (Claude / Codex / OpenCode)
moralmaxxing handoff --latest --copy
```

Handoffs preserve objectives, verified facts/decisions, modified files, commands, errors/failed experiments, preferences, genuine security concerns, and open next steps; strip greetings, filler, apologies, repetitive disclaimers, and lecturing; and include a note telling the receiving agent to evaluate the task independently.

## Read & Edit Prompts or Config

```bash
moralmaxxing config show --scope user
moralmaxxing config path --scope user
moralmaxxing prompt show --scope user
moralmaxxing prompt set --scope user --file my-prompt.md --write
```

Inside any supported tool, run `/moralmaxxing` to read active prompt configs, trim noise, and propagate updates.

## Command Reference

| Command | Purpose |
| --- | --- |
| `moralmaxxing status` | Auto-detect installed providers, config path, and manifest state |
| `moralmaxxing config show\|init\|path` | Inspect or initialize centralized `config.json` |
| `moralmaxxing setup` | One-shot persistent setup (`--scope repo\|user\|all`, `--tools`, `--mode`, `--write`) |
| `moralmaxxing uninstall` | Full reversible rollback from `manifest.json` (`--write`) |
| `moralmaxxing prompt show\|set` | Read or update managed prompt files and provider configs |
| `moralmaxxing launch <tool>` | Print or `--exec` verified CLI flags (`claude`, `codex`, `opencode`, `agy`) |
| `moralmaxxing t3-handoff` | Pull a T3 Code thread, generate a clean handoff, copy or `--start` on another provider |
| `moralmaxxing handoff` | Summarize an explicit transcript, stdin (`-`), or `--latest` local CLI session |
| `moralmaxxing budget` | Show byte and estimated-token cost of instructions, rules, skills, and commands |
| `moralmaxxing audit` | Flag duplicate rules, unsolicited license/TOS checks, disclaimers, and filler |
| `moralmaxxing apply` | Preview diff or trim user-owned instruction files with `.bak` backups |
| `moralmaxxing eval` | Reproducible offline or live A/B reliability evaluations ([docs/EVALUATION.md](docs/EVALUATION.md)) |
| `moralmaxxing install-skills` | Install only the portable skills and slash commands |

## Verified vs. Unsupported

- **Verified live on Windows:** auto-detection (`status`), dry-run `setup` against real local configs, `t3 thread list` / `t3 thread show` JSON parsing and live `t3-handoff` output on an existing T3 Code thread, and **23/23 unit & regression tests**.
- **Documented limitations:** see [docs/LIMITATIONS.md](docs/LIMITATIONS.md) (no vendor binary patching, no harmful request-laundering, `agy` CLI flags unverified on host, offline `eval` uses synthetic CI fixtures unless run live).

## Development

```bash
python -m unittest discover -s tests -v
```

CI runs across Python 3.10, 3.12, and 3.13 (`.github/workflows/ci.yml`).

## License

MIT
