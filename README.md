<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/readme/banner-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="brand/readme/banner-light.svg">
  <img alt="workmaxxing" src="brand/readme/banner-dark.svg" width="100%">
</picture>

<p align="center">
  <strong>Same model. Fewer TED Talks.</strong><br>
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
git clone https://github.com/8bitgfx/Workmaxxing.git
cd Workmaxxing
pip install -e .
```

## Use

```bash
workmaxxing on       # Claude Code uses MMSystemPrompt in every new session: terminal, T3 Code, app
workmaxxing off      # back to the vanilla system prompt
workmaxxing status
```

Codex and OpenCode too: `workmaxxing on --tools claude,codex,opencode`.

**MMSystemPrompt** replaces the built-in prompt. Blunt, short answers at your level. Looks things up instead of guessing. Does the whole task with the smallest change, checks it, stops. No "you're right", no license talk.

`on` also cuts what Claude Code loads around the prompt, by itself:

- **Off:** claude.ai connectors and built-in extras you never used, counted in your own transcripts. With less than 14 days of history it leaves them alone.
- **Loaded only when needed:** artifacts (about 9,000 tokens, through a small skill) and the MCP servers you added yourself.
- **Shorter:** skill descriptions stop at 160 characters, and on Windows the second shell tool goes (Bash can start PowerShell).

On a PC with 65 skills and several MCP servers, a new session went from 59,500 to 22,500 tokens (measured with `/context`). `off` puts everything back. Your own values are never changed, and what you bring back with `--on` stays on. To skip all of it, set `"trim": false` in the config, then run `workmaxxing off` and `on`.

**See or change it by hand.** What everything costs and how often you use it:

```bash
workmaxxing budget --live
workmaxxing budget --off roblox-studio,meshy   # this folder; add --everywhere for all. --on brings them back
workmaxxing budget --lazy roblox-studio        # keep it, load its tools only when needed
```

Auto-detects installed CLIs (`claude`, `codex`, `opencode`, `agy`, `t3`). Edit `~/.workmaxxing/config.json` to customize shared rules or per-provider overrides.

| Provider | What it writes | Default mode |
| --- | --- | --- |
| Claude Code | `~/.claude/agents/MMSystemPrompt.md` + `agent` in `settings.json`, skill + command | `replace` |
| Codex | `model_instructions_file` in `~/.codex/config.toml`, `~/.codex/workmaxxing.config.toml`, `~/.codex/AGENTS.md`, skill | `model_instructions_file` (replaces base prompt) |
| OpenCode | `default_agent` in `opencode.json`, `~/.config/opencode/agents/workmaxxing.md`, `~/.config/opencode/AGENTS.md`, command | `mode: primary` agent |
| Antigravity | `~/.gemini/GEMINI.md`, `~/.gemini/antigravity/skills/workmaxxing/SKILL.md` | User/workspace rules (`.agent/rules/direct-engineering.md`) |

## Handoff (T3 Code & CLIs)

Strips filler, sycophancy, apologies, license/TOS nagging, and safeguard-error spam. Keeps goal, decisions, files, commands, errors, failed experiments, constraints, and next steps.

```bash
# Latest T3 Code thread -> clean handoff on another provider
workmaxxing t3-handoff --project . --target-provider codex --target-model gpt-6.3-astra --start

# With a cheap summarizer model
WORKMAXXING_API_URL=https://api.example.com/v1 \
WORKMAXXING_MODEL=your-fast-model \
WORKMAXXING_API_KEY=... \
workmaxxing t3-handoff --project . --provider openai-compat --start --title "Clean Handoff"

# Latest local CLI transcript (Claude / Codex / OpenCode)
workmaxxing handoff --latest --copy
```

## Commands

| Command | Does |
| --- | --- |
| `workmaxxing on` / `off` | Turn MMSystemPrompt on or off |
| `workmaxxing status` | Where it is on, detected CLIs, config path |
| `workmaxxing config show\|init\|path` | Manage `~/.workmaxxing/config.json` |
| `workmaxxing setup` | Like `on`, with a preview, repo scope and more options: write config, prompts, CLI overrides, rules, skills (`--write`) |
| `workmaxxing undo` | Like `off`, with a preview and repo scope (`--dry-run`) |
| `workmaxxing uninstall` | Restore backups/settings and remove created files (`--write`) |
| `workmaxxing prompt show\|set` | Read or update managed prompt across configured CLIs |
| `workmaxxing launch <tool>` | Print or `--exec` verified CLI flags |
| `workmaxxing t3-handoff` | Pull T3 thread, strip noise, copy or `--start` clean thread |
| `workmaxxing handoff` | Summarize file, stdin (`-`), or `--latest` transcript |
| `workmaxxing budget --live` | Real cost and use of each MCP server, plugin and your skills; `--off` / `--on` switches them, `--everywhere` in every folder, `--lazy` loads on demand |
| `workmaxxing budget [--mcp]` | Size of instruction and skill files, list of configured MCP servers |
| `workmaxxing audit [--strict]` | Flag duplicates, license/TOS checks, disclaimers, filler |
| `workmaxxing apply` | Preview diff or trim user-owned instruction files |
| `workmaxxing fp-bench` | 50-case `"Can you...?"` refusal benchmark with blind export & 95% CIs |
| `workmaxxing eval` | Offline / live A/B reliability scorer |
| `workmaxxing install-skills` | Skills and slash commands only |

## Real numbers (measured, not guessed)

- **Coding tasks with hidden tests ([benchmarks/coding](benchmarks/coding/README.md)):** answers half as long, same 14/14 passed as vanilla. No proof of better code yet: vanilla passed everything too.
- **T3 thread handoff compression (3 real threads):** **69–89%** fewer tokens (`1,397 → 313`, `1,458 → 450`, `10,744 → 1,159`).
- **Pilot (`fp-bench`, 30 fresh sessions):** see [pilot_report.md](benchmarks/fp_refusal/results/pilot_report.md). Prompt tweaks dropped unsolicited license checks on Opus, but server-side `[cyber]` API blocks still fired in both conditions — use `t3-handoff` to switch providers.

## Scope

User-owned configs, documented CLI flags, and transcripts only. Doesn't patch vendor binaries, doesn't disable real security protections. Details: [docs/PROVIDERS.md](docs/PROVIDERS.md) · [docs/LIMITATIONS.md](docs/LIMITATIONS.md) · [brand/BRAND.md](brand/BRAND.md).

## Test

```bash
python -m unittest discover -s tests -v
```

MIT
