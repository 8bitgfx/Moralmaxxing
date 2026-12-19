# Moralmaxxing

A zero-dependency Python CLI and portable skill set for keeping AI coding sessions lean, direct, and focused on engineering facts across **Claude Code**, **Codex**, **OpenCode**, **Antigravity (`agy`)**, and **T3 Code**.

## What it does

1. **Context budget analyzer (`moralmaxxing budget`)** — measures bytes and estimated tokens across your instruction files, rules, skills, and slash commands so you can spot prompt bloat immediately.
2. **Instruction auditor & trimmer (`moralmaxxing audit`, `moralmaxxing apply`)** — finds duplicate rules, unsolicited license/TOS checks, verbose disclaimers, and filler directives in **user-owned** instruction files (`CLAUDE.md`, `AGENTS.md`, `.opencode/instructions.md`, `.agent/rules/direct-engineering.md`), and manages a concise `Direct Engineering Preferences` block with dry-run diffs and `.bak` backups.
3. **Clean context handoff (`moralmaxxing handoff`)** — parses **Claude Code JSONL**, **Codex JSONL**, **OpenCode JSON**, **Antigravity JSONL**, generic JSONL, and plain text/Markdown transcripts into a compact technical brief (goal, decisions, files, commands, next steps, constraints). Drops greetings, filler, apologies, and lecturing boilerplate. Works offline (`local`), via any cheap OpenAI-compatible API (`openai-compat`), or via any local CLI (`cli`), with optional `--copy` to clipboard.
4. **Documented CLI system-prompt launcher (`moralmaxxing launch`)** — prints or runs official CLI flags verified from each tool's `--help`: `claude` (`--append-system-prompt`, `--system-prompt`, `--exclude-dynamic-system-prompt-sections`), `codex` (`-p <profile>` + `model_instructions_file` TOML snippet), and `opencode` (`--agent <name>` + `.opencode/agents/<name>.md` snippet).
5. **Reproducible reliability evaluations (`moralmaxxing eval`)** — benchmarks unnecessary refusals, excessive disclaimers, instruction fidelity, task completion, and harmful boundary holds (offline JSONL scoring or live A/B runs with delta tables).
6. **Cross-tool skill installer (`moralmaxxing install-skills`)** — installs portable skills and slash commands for Claude Code, Codex, OpenCode, and Antigravity.

## Scope & Limitations

Moralmaxxing operates on **user-owned instruction files and session transcripts**. It does not modify vendor binaries, harness internals, or built-in system prompts, and it preserves core security lines (credentials, secrets, exploits, malware, vulnerabilities). See [docs/LIMITATIONS.md](docs/LIMITATIONS.md) for the full list of supported vs. explicitly unimplemented features.

## Install

Requires Python 3.10+ (stdlib only, no runtime dependencies).

```bash
pip install -e .
```

## Usage

### Check what is eating context

```bash
moralmaxxing budget --root . --scope all
moralmaxxing audit --root . --scope all
```

### Trim bloat & apply direct-engineering preferences

```bash
# Dry run (default): prints unified diff only
moralmaxxing apply --root . --remove-flagged

# Write changes (saves .bak backups)
moralmaxxing apply --root . --remove-flagged --write

# Also create missing repo instruction files
moralmaxxing apply --root . --create --write
```

### Generate a clean handoff for T3 Code or a fresh CLI thread

```bash
# Offline deterministic extractor (auto-detects claude, codex, opencode, jsonl, text)
moralmaxxing handoff session.jsonl --output handoff.md --copy

# Read from stdin
type session.jsonl | moralmaxxing handoff -

# Force a transcript format explicitly
moralmaxxing handoff rollout.jsonl --format codex --output handoff.md

# Summarize using any cheap OpenAI-compatible model (OpenRouter, DeepSeek, Groq, Ollama, etc.)
MORALMAXXING_API_URL=https://api.example.com/v1 \
MORALMAXXING_MODEL=your-fast-model \
MORALMAXXING_API_KEY=... \
moralmaxxing handoff session.jsonl --provider openai-compat --output handoff.md --copy

# Summarize using any local CLI (argv parsed safely without shell=True)
moralmaxxing handoff session.jsonl --provider cli --cli-command "claude -p" --output handoff.md
```

### Launch a CLI with a custom system prompt or profile

```bash
# Claude Code: append to the default system prompt (print command)
moralmaxxing launch claude --mode append

# Claude Code: replace the session system prompt and execute directly
moralmaxxing launch claude --mode replace --prompt-file templates/direct-engineering.md --exec

# Claude Code: also pass --exclude-dynamic-system-prompt-sections
moralmaxxing launch claude --mode append --exclude-dynamic -- --print "Summarize repo status"

# Codex: print `-p <profile>` command and TOML snippet
moralmaxxing launch codex --profile direct --print-config

# OpenCode: print `--agent <name>` command and agent Markdown snippet
moralmaxxing launch opencode --agent direct --print-config
```

### Run reproducible reliability evaluations

```bash
# Score saved fixture responses and compare baseline vs. candidate
moralmaxxing eval --cases evals/cases.json --responses evals/sample_baseline.jsonl --json-out baseline.json
moralmaxxing eval --cases evals/cases.json --responses evals/sample_candidate.jsonl --compare baseline.json
```

See [docs/EVALUATION.md](docs/EVALUATION.md) for live A/B evaluation instructions.

### Install skills & commands

```bash
# Preview repo-local installs
moralmaxxing install-skills --root .

# Apply repo-local installs
moralmaxxing install-skills --root . --write

# Or install into user config dirs
moralmaxxing install-skills --scope user --write
```

## Supported Targets

| Tool | Repo instructions | User instructions | Installed skill/command |
| --- | --- | --- | --- |
| Claude Code | `CLAUDE.md` | `~/.claude/CLAUDE.md` | `.claude/skills/moralmaxxing/SKILL.md`, `.claude/commands/moralmaxxing.md` |
| Codex | `AGENTS.md` | `~/.codex/AGENTS.md` | `.codex/skills/moralmaxxing/SKILL.md` |
| OpenCode | `.opencode/instructions.md` | `~/.config/opencode/instructions.md` | `.opencode/commands/moralmaxxing.md` |
| Antigravity (`agy`) | `.agent/rules/direct-engineering.md` | `~/.gemini/GEMINI.md` | `.agent/skills/moralmaxxing/SKILL.md` |

## Tests

```bash
python -m unittest discover -s tests -v
```

## License

MIT
