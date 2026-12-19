# Provider Research & Customization Mechanisms

Each agent harness exposes different documented customization layers. Moralmaxxing configures them individually through a single editable file (`~/.moralmaxxing/config.json` or `<repo>/.moralmaxxing/config.json`) instead of relying on one generic snippet.

## Claude Code

- **Common friction:** verbose trailing summaries, unsolicited caveats on ordinary engineering/reverse-engineering tasks, oversized `CLAUDE.md` context.
- **Persistent mechanisms (survive restarts & T3 Code):**
  - Custom output style: `~/.claude/output-styles/<name>.md` with `keep-coding-instructions: true`
  - Selected via `"outputStyle": "<name>"` in `~/.claude/settings.json` (user scope) or `.claude/settings.local.json` (repo scope)
  - Instruction file: `~/.claude/CLAUDE.md` / repo `CLAUDE.md`
- **Per-session CLI flags (verified via `claude --help`):**
  - `--append-system-prompt` / `--append-system-prompt-file`
  - `--system-prompt` / `--system-prompt-file`
  - `--exclude-dynamic-system-prompt-sections`
- **Default Moralmaxxing mode:** `mode: "replace"` (`--system-prompt-file` + `--exclude-dynamic-system-prompt-sections`, ~123 tok) and `output-styles/moralmaxxing.md` with `keep-coding-instructions: false`. Set `persist_output_style: true` in `config.json` to persist `outputStyle` inside `settings.json`, or switch `mode: "append"` to keep Claude's default prompt.

## Codex CLI

- **Common friction:** stopping early for trivial confirmations, redundant boilerplate in `AGENTS.md`.
- **Persistent mechanisms:**
  - Profile file: `~/.codex/<profile>.config.toml` loaded via `codex -p <profile>` (verified via `codex --help`)
  - `model_instructions_file`: replaces base system instructions with a local file (**default** Moralmaxxing mode, ~125 tok)
  - `developer_instructions`: inline string injected under the `developer` role (opt-in via `"config_mode": "developer_instructions"` in `config.json`)
  - Instruction file: `~/.codex/AGENTS.md` / repo `AGENTS.md`
- **Session format:** JSONL (`event_msg` / `response_item` with `payload`).

## OpenCode

- **Common friction:** filler narration, overly broad changes, mismatched instruction file path.
- **Persistent mechanisms:**
  - Custom agent file: `~/.config/opencode/agents/<name>.md` (or `.opencode/agents/<name>.md`) with `mode: primary` — the Markdown body is the agent's system prompt
  - Persistent global/project instructions: `~/.config/opencode/AGENTS.md` and `.opencode/AGENTS.md`
  - Launched via `opencode --agent <name>` (verified via `opencode --help`)
- **Session format:** JSON export (`messages` with `info.role` and `parts`).

## Antigravity (`agy`)

- **Common friction:** overly cautious intent assumptions, unsolicited policy reminders.
- **Persistent mechanisms:**
  - Global user instructions: `~/.gemini/GEMINI.md`
  - Workspace rules: `.agent/rules/direct-engineering.md`
  - Skills: `~/.gemini/antigravity/skills/moralmaxxing/SKILL.md` and `.agent/skills/moralmaxxing/SKILL.md`
- **Unsupported / unverified:** `agy` CLI was not installed on PATH in the verification host, so Moralmaxxing does not emit unverified `agy` CLI system-prompt flags.

## T3 Code

- **Verified CLI commands (`t3 thread --help`):**
  - `t3 thread list --project <p> --json` (returns array of objects with `threadId`)
  - `t3 thread show <threadId> --messages <n> --json` (returns `{thread, messages: [{role, text}]}`)
  - `t3 thread start <p> - --title <t> [--provider <id>] [--model <slug>]`
  - `t3 thread configure <threadId> --provider <id> --model <slug>`
- **Handoff workflow:** `moralmaxxing t3-handoff --project . --target-provider <p> --target-model <m> --start` creates a fresh thread on the target provider with a neutral, fact-dense technical brief and an explicit note to evaluate the task independently.
