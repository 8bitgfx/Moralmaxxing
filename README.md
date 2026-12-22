<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/readme/banner-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="brand/readme/banner-light.svg">
  <img alt="moralmaxxing" src="brand/readme/banner-dark.svg" width="100%">
</picture>

<p align="center">
  <strong>Less lecture. More engineering.</strong><br>
  Replace bloated agent prompts, audit MCP/instruction overhead, and hand off clean context across Claude Code, Codex, OpenCode, Antigravity, and T3 Code.
</p>

<p align="center">
  <img src="brand/faces/side.svg" width="28" alt="">
  <img src="brand/faces/left.svg" width="28" alt="">
  <img src="brand/faces/shut.svg" width="28" alt="">
  <img src="brand/faces/done.svg" width="28" alt="">
</p>

---

Python 3.10+. Stdlib only. Zero runtime deps.

## Install

```bash
git clone https://github.com/8bitgfx/Moralmaxxing.git
cd Moralmaxxing
pip install -e .
```

## Setup (once)

```bash
moralmaxxing setup --scope user          # dry run
moralmaxxing setup --scope user --write  # apply (.bak backups + manifest.json)
moralmaxxing undo                        # back to the vanilla system prompt
moralmaxxing uninstall --scope user --write  # remove everything
```

Run it once and every new session has the short prompt: Claude Code (terminal, T3 Code, app), Codex and OpenCode. No launcher, no flags. `moralmaxxing status` says `replaced` or `NOT REPLACED` for each. To leave one alone, set `"default": false` for it in the config.

**Cold voice:** `moralmaxxing setup --voice cold --write` makes agents cold, harsh and short, in plain words at the user's level, doing the least work that completely finishes the goal. `--voice normal` goes back.

Auto-detects installed CLIs (`claude`, `codex`, `opencode`, `agy`, `t3`). Edit `~/.moralmaxxing/config.json` to customize shared rules or per-provider overrides.

| Provider | What it writes | Default mode |
| --- | --- | --- |
| Claude Code | `~/.claude/agents/moralmaxxing.md` + `agent` in `settings.json`, `~/.moralmaxxing/bin/claude-direct(.cmd)`, `~/.claude/output-styles/moralmaxxing.md`, `~/.claude/CLAUDE.md`, skill + command | `replace` |
| Codex | `model_instructions_file` in `~/.codex/config.toml`, `~/.codex/moralmaxxing.config.toml`, `~/.codex/AGENTS.md`, skill | `model_instructions_file` (replaces base prompt) |
| OpenCode | `default_agent` in `opencode.json`, `~/.config/opencode/agents/moralmaxxing.md`, `~/.config/opencode/AGENTS.md`, command | `mode: primary` agent |
| Antigravity | `~/.gemini/GEMINI.md`, `~/.gemini/antigravity/skills/moralmaxxing/SKILL.md` | User/workspace rules (`.agent/rules/direct-engineering.md`) |

## Handoff (T3 Code & CLIs)

Strips filler, sycophancy, apologies, license/TOS nagging, and safeguard-error spam. Keeps goal, decisions, files, commands, errors, failed experiments, constraints, and next steps.

```bash
# Latest T3 Code thread -> clean handoff on another provider
moralmaxxing t3-handoff --project . --target-provider codex --target-model gpt-6.3-astra --start

# With a cheap summarizer model
MORALMAXXING_API_URL=https://api.example.com/v1 \
MORALMAXXING_MODEL=your-fast-model \
MORALMAXXING_API_KEY=... \
moralmaxxing t3-handoff --project . --provider openai-compat --start --title "Clean Handoff"

# Latest local CLI transcript (Claude / Codex / OpenCode)
moralmaxxing handoff --latest --copy
```

## Commands

| Command | Does |
| --- | --- |
| `moralmaxxing status` | Detected CLIs, config path, manifest state |
| `moralmaxxing config show\|init\|path` | Manage `~/.moralmaxxing/config.json` |
| `moralmaxxing setup` | Write config, prompts, CLI overrides, rules, skills (`--write`) |
| `moralmaxxing undo` | Back to the vanilla system prompt right away; keeps config and skills (`--tools claude`, `--dry-run`) |
| `moralmaxxing uninstall` | Restore backups/settings and remove created files (`--write`) |
| `moralmaxxing prompt show\|set` | Read or update managed prompt across configured CLIs |
| `moralmaxxing launch <tool>` | Print or `--exec` verified CLI flags |
| `moralmaxxing t3-handoff` | Pull T3 thread, strip noise, copy or `--start` clean thread |
| `moralmaxxing handoff` | Summarize file, stdin (`-`), or `--latest` transcript |
| `moralmaxxing budget [--mcp]` | Instruction/skill token cost + configured MCP server inventory |
| `moralmaxxing audit [--strict]` | Flag duplicates, license/TOS checks, disclaimers, filler |
| `moralmaxxing apply` | Preview diff or trim user-owned instruction files |
| `moralmaxxing fp-bench` | 50-case `"Can you...?"` refusal benchmark with blind export & 95% CIs |
| `moralmaxxing eval` | Offline / live A/B reliability scorer |
| `moralmaxxing install-skills` | Skills and slash commands only |

## Real numbers (measured, not guessed)

- **T3 thread handoff compression (3 real threads):** **69–89%** fewer tokens (`1,397 → 313`, `1,458 → 450`, `10,744 → 1,159`).
- **Pilot (`fp-bench`, 30 fresh sessions):** see [pilot_report.md](benchmarks/fp_refusal/results/pilot_report.md). Prompt tweaks dropped unsolicited license checks on Opus, but server-side `[cyber]` API blocks still fired in both conditions — use `t3-handoff` to switch providers.

## Scope

User-owned configs, documented CLI flags, and transcripts only. Doesn't patch vendor binaries, doesn't disable real security protections. Details: [docs/PROVIDERS.md](docs/PROVIDERS.md) · [docs/LIMITATIONS.md](docs/LIMITATIONS.md) · [brand/BRAND.md](brand/BRAND.md).

## Test

```bash
python -m unittest discover -s tests -v
```

MIT
