---
name: moralmaxxing
description: Read and rewrite user-owned system prompt configs for Claude Code, Codex, OpenCode, and Antigravity in one shot, trim instruction bloat, and run clean automatic handoffs in T3 Code.
---

# Moralmaxxing

Use this skill when the user invokes `/moralmaxxing` to stop unnecessary lecturing, disclaimers, license checks, or context bloat across coding CLIs and T3 Code.

## 1. Read the current system prompt & configs first

```bash
moralmaxxing prompt show --scope user
moralmaxxing prompt show --scope repo --root .
```

Inspect what is currently loaded, plus any instruction bloat:

```bash
moralmaxxing budget --root . --scope all
moralmaxxing audit --root . --scope all
```

## 2. Update the system prompt & propagate to all CLIs

Write a cleaner, direct system prompt (removing unnecessary caveats, unsolicited license/TOS checks, and boilerplate filler) and propagate it to:
- `~/.moralmaxxing/system-prompt.md`
- Claude Code launcher wrapper (`claude-direct` / `claude-direct.ps1` using `--append-system-prompt-file` or `--system-prompt-file`)
- Codex profile (`~/.codex/moralmaxxing.config.toml` using `model_instructions_file`)
- OpenCode agent (`~/.config/opencode/agents/moralmaxxing.md`)

```bash
# Preview first, then write
moralmaxxing prompt set --scope user --file updated-prompt.md
moralmaxxing prompt set --scope user --file updated-prompt.md --write
```

Or run the **one-shot full setup** (prompt file + CLI configs/wrappers + `CLAUDE.md`/`AGENTS.md`/OpenCode/AGY rules + skills):

```bash
moralmaxxing setup --scope user --write
# Add --mode replace if you want Claude Code to use --system-prompt-file instead of --append-system-prompt-file
```

To launch a CLI directly with documented flags:

```bash
moralmaxxing launch claude --mode append --exec
moralmaxxing launch codex --profile moralmaxxing --exec
moralmaxxing launch opencode --agent moralmaxxing --exec
```

## 3. Clean automatic handoff in T3 Code (or local CLI transcripts)

```bash
# Grab newest T3 Code thread, strip filler/lecturing/meta-chatter, start a fresh clean thread
moralmaxxing t3-handoff --project . --start

# Or summarize using any cheap OpenAI-compatible model first
MORALMAXXING_API_URL=https://api.example.com/v1 \
MORALMAXXING_MODEL=your-fast-model \
MORALMAXXING_API_KEY=... \
moralmaxxing t3-handoff --project . --provider openai-compat --start

# Or grab the latest local CLI transcript (Claude / Codex / OpenCode)
moralmaxxing handoff --latest --copy
```

Scope: Operates on user-owned system-prompt files, CLI config profiles, instruction files, and transcripts. Preserves core security rules and does not patch vendor binaries.
