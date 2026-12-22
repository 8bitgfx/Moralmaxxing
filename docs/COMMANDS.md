# Commands

Python 3.10+. Stdlib only. Zero runtime deps.

## On and off

```bash
workmaxxing on       # Claude Code uses MMSystemPrompt in every new session: terminal, T3 Code, app
workmaxxing off      # puts your setup back as it was
workmaxxing status
```

Codex and OpenCode too: `workmaxxing on --tools claude,codex,opencode`. The automatic cuts below are for Claude Code only.

**MMSystemPrompt** is a custom agent that runs in place of the default prompt. It is one part of Workmaxxing, next to the cuts below. Blunt, short answers at your level. Looks things up instead of guessing. Does the whole task with the smallest change, checks it, stops. No "you're right", no license talk.

`on` also removes flagged lines (license checks, forced disclaimers, filler) from your user instruction files, with a `.bak` backup. `off` restores them if you have not edited the file since.

## Automatic cuts

`on` also cuts what Claude Code loads around the prompt, by itself:

- **Off:** claude.ai connectors and built-in extras you never used, counted in your own transcripts. With less than 14 days of history it leaves them alone.
- **Loaded only when needed:** artifacts (about 9,000 tokens, through a small skill) and the MCP servers you added yourself.
- **Shorter:** skill descriptions stop at 100 characters, and on Windows the second shell tool goes (Bash can start PowerShell).

On a PC with 65 skills and several MCP servers, a new session went from 59,500 to about 19,800 tokens (measured with `/context`). `off` puts the cuts back. Your own setting values are never changed, and what you bring back everywhere with `--on` stays on. To skip all of it, set `"trim": false` in the config, then run `workmaxxing off` and `on`.

In real sessions the start is the small part. Over three weeks on that PC, 80% of all tool output was command output, and most of that came from dumps of over 10,000 characters. So the prompt also tells Claude Code to print only what it needs. A lower output cap (`bashOutputMaxChars`) was tested and left out: it added steps and saved nothing more.

## Budget: see or change it by hand

What everything costs and how often you use it:

```bash
workmaxxing budget --live
workmaxxing budget --off roblox-studio,meshy   # this folder; add --everywhere for all. --on brings them back
workmaxxing budget --lazy roblox-studio        # keep it, load its tools only when needed
```

## Providers and config

Detects installed CLIs (`claude`, `codex`, `opencode`, `agy`, `t3`). Edit `~/.workmaxxing/config.json` to customize shared rules or per-provider overrides. Details: [PROVIDERS.md](PROVIDERS.md).

| Provider | What it writes | Default mode |
| --- | --- | --- |
| Claude Code | `~/.claude/agents/MMSystemPrompt.md` + `agent` in `settings.json`, skill + command | `replace` |
| Codex | `model_instructions_file` in `~/.codex/config.toml`, `~/.codex/workmaxxing.config.toml`, `~/.codex/AGENTS.md`, skill | `model_instructions_file` (replaces base prompt) |
| OpenCode | `default_agent` in `opencode.json`, `~/.config/opencode/agents/workmaxxing.md`, `~/.config/opencode/AGENTS.md`, command | `mode: primary` agent |
| Antigravity | `~/.gemini/GEMINI.md`, `~/.gemini/antigravity/skills/workmaxxing/SKILL.md` | User/workspace rules (`.agent/rules/direct-engineering.md`) |

## Handoff (T3 Code and CLIs)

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

## All commands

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
| `workmaxxing eval` | Offline / live A/B reliability scorer ([EVALUATION.md](EVALUATION.md)) |
| `workmaxxing install-skills` | Skills and slash commands only |

## Measured numbers

- **Coding tasks with hidden tests ([benchmarks/coding](../benchmarks/coding/README.md)):** answers half as long, same 14/14 passed as vanilla. No proof of better code yet: vanilla passed everything too.
- **T3 thread handoff compression (3 real threads):** **69–89%** fewer tokens (`1,397 → 313`, `1,458 → 450`, `10,744 → 1,159`).
- **Pilot (`fp-bench`, 30 fresh sessions):** see [pilot_report.md](../benchmarks/fp_refusal/results/pilot_report.md). Prompt tweaks dropped unsolicited license checks on Opus, but server-side `[cyber]` API blocks still fired in both conditions. Use `t3-handoff` to switch providers.

## Scope

User-owned configs, documented CLI flags, and transcripts only. Doesn't patch vendor binaries, doesn't disable real security protections. More: [PROVIDERS.md](PROVIDERS.md), [LIMITATIONS.md](LIMITATIONS.md), [BRAND.md](../brand/BRAND.md).

## Test

```bash
python -m unittest discover -s tests -v
```
