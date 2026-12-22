# Provider Research & Customization Mechanisms

Each agent harness exposes different documented customization layers. Workmaxxing configures them individually through a single editable file (`~/.workmaxxing/config.json` or `<repo>/.workmaxxing/config.json`) instead of relying on one generic snippet.

## Claude Code

- **Common friction:** verbose trailing summaries, unsolicited caveats on ordinary engineering/reverse-engineering tasks, oversized `CLAUDE.md` context.
- **What replaces the built-in prompt:** the `agent` setting, which runs the main session with that agent's own prompt, or `--system-prompt-file` for one session. Measured on Claude Code 2.1.354 with no tools or MCP servers, whole request:

  | Start | Tokens | Built-in prompt |
  | --- | --- | --- |
  | plain `claude` | 4,205 | kept |
  | output style, `keep-coding-instructions: false` | 4,470 | kept, style added |
  | `--system-prompt-file` | 1,598 | replaced |
  | `"agent"` in settings (one-line test prompt) | 1,403 | replaced |

- **Default:** `~/.claude/agents/MMSystemPrompt.md` plus `"agent": "MMSystemPrompt"` in `~/.claude/settings.json`. Tested with the CLI and with the way T3 Code starts Claude: tools, OS and folder info stay, and T3 Code's own instructions are still added. The desktop app and IDE extensions read the same file, but were not tested. If the agent file is missing, Claude starts with its built-in prompt.
- **Not covered:** an account with its own `CLAUDE_CONFIG_DIR`.
- **Added on top, not a replacement:** `CLAUDE.md` (setup writes the rules there only when the prompt is not replaced, so they never load twice).
- **`mode: "append"`** in `config.json` keeps Claude's built-in prompt.

- **Trims:** `skillListingMaxDescChars: 160`, and `CLAUDE_CODE_USE_POWERSHELL_TOOL=0` on Windows when Git Bash is there. Only written when the user has no value of their own.
- **Automatic cuts** (`autocut.py`): `on` switches off never-used claude.ai connectors (`deniedMcpServers`) and optional built-in tools (`permissions.deny`), sets `CLAUDE_CODE_DISABLE_ARTIFACT=1` with an `artifacts` skill that runs them in a side session, and sets `alwaysLoad: false` on the user's own MCP servers. Recorded in `~/.workmaxxing/cuts.json`, undone by `off`.
- **The rest of the context:** `workmaxxing budget --live` measures each MCP server, plugin, optional built-in tool and the user's skills with `claude -p /context` (no model call). `--off` writes `deniedMcpServers`, `enabledPlugins`, `permissions.deny` and `skillOverrides` to the folder's `.claude/settings.local.json`. T3 Code passes its own MCP servers per session, so they are not in the list. `--everywhere` writes the same keys to `~/.claude/settings.json`; `--lazy` sets `alwaysLoad: false` on a server in `~/.claude.json`.

## Codex CLI

- **Common friction:** stopping early for trivial confirmations, redundant boilerplate in `AGENTS.md`.
- **Persistent mechanisms:**
  - Profile file: `~/.codex/<profile>.config.toml` loaded via `codex -p <profile>` (verified via `codex --help`)
  - `model_instructions_file`: replaces base system instructions with a local file (**default** Workmaxxing mode, ~125 tok)
  - `developer_instructions`: inline string injected under the `developer` role (opt-in via `"config_mode": "developer_instructions"` in `config.json`)
  - Instruction file: `~/.codex/AGENTS.md` / repo `AGENTS.md`
- **Session format:** JSONL (`event_msg` / `response_item` with `payload`).

- **Default:** a top-level `model_instructions_file` in `~/.codex/config.toml` (tested on 0.172.0: a one-line question went from 24,945 to 19,558 tokens). The profile above is for one session.

## OpenCode

- **Common friction:** filler narration, overly broad changes, mismatched instruction file path.
- **Persistent mechanisms:**
  - Custom agent file: `~/.config/opencode/agents/<name>.md` (or `.opencode/agents/<name>.md`) with `mode: primary` — the Markdown body is the agent's system prompt
  - Persistent global/project instructions: `~/.config/opencode/AGENTS.md` and `.opencode/AGENTS.md`
  - Launched via `opencode --agent <name>` (verified via `opencode --help`)
- **Session format:** JSON export (`messages` with `info.role` and `parts`).

- **Default:** `default_agent` in `~/.config/opencode/opencode.json` (tested on 2.6.6). With an `opencode.jsonc`, setup prints the line to add instead of rewriting the file.

## Antigravity (`agy`)

- **Common friction:** overly cautious intent assumptions, unsolicited policy reminders.
- **Persistent mechanisms:**
  - Global user instructions: `~/.gemini/GEMINI.md`
  - Workspace rules: `.agent/rules/direct-engineering.md`
  - Skills: `~/.gemini/antigravity/skills/workmaxxing/SKILL.md` and `.agent/skills/workmaxxing/SKILL.md`
- **Unsupported / unverified:** `agy` CLI was not installed on PATH in the verification host, so Workmaxxing does not emit unverified `agy` CLI system-prompt flags.

## T3 Code

- **Verified CLI commands (`t3 thread --help`):**
  - `t3 thread list --project <p> --json` (returns array of objects with `threadId`)
  - `t3 thread show <threadId> --messages <n> --json` (returns `{thread, messages: [{role, text}]}`)
  - `t3 thread start <p> - --title <t> [--provider <id>] [--model <slug>]`
  - `t3 thread configure <threadId> --provider <id> --model <slug>`
- **Handoff workflow:** `workmaxxing t3-handoff --project . --target-provider <p> --target-model <m> --start` creates a fresh thread on the target provider with a neutral, fact-dense technical brief and an explicit note to evaluate the task independently.
