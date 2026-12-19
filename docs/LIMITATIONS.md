# Scope & Explicit Limitations

Moralmaxxing focuses on **user-controlled** reliability improvements: reducing context bloat, removing repetitive boilerplate from user-owned instruction files, generating concise technical handoffs, and benchmarking agent behavior.

## Supported

- One-shot reversible setup (`setup`) and rollback (`uninstall`) backed by `manifest.json`, with centralized editable `config.json` and per-provider overrides.
- Auto-detection of installed CLIs and config directories (`status`, default `--tools` in `setup`).
- Persistent native provider configs: Claude Code output style (`~/.claude/output-styles/<name>.md` + `outputStyle` in `settings.json`) + wrapper script, Codex profile (`developer_instructions` or `model_instructions_file`), OpenCode agent (`mode: primary`) + `AGENTS.md`, and Antigravity `GEMINI.md` / `.agent/rules/`.
- Reading and propagating updates to the managed system prompt across configured CLIs (`prompt show`, `prompt set`).
- Auditing byte and estimated-token cost across user-owned instruction files, rules, skills, and slash commands (`budget`, `audit`).
- Trimming duplicate rules, unsolicited license/TOS checks, verbose disclaimer directives, and filler lines from user-owned files (`apply`, dry-run by default with `.bak` backups).
- Parsing Claude Code JSONL, Codex JSONL, OpenCode JSON, Antigravity JSONL, generic JSONL, and plain text/Markdown transcripts into compact technical handoff briefs (`handoff`, including `--latest`).
- Pulling the latest (or specified) T3 Code thread, summarizing cleanly, and optionally starting a new thread via `t3 thread` (`t3-handoff`).
- Installing portable skills/commands for Claude Code, Codex, OpenCode, and Antigravity (`install-skills`).
- Building or running documented CLI invocations (`launch`) using verified flags (`claude --append-system-prompt` / `--system-prompt`, `codex -p <profile>`, `opencode --agent <name>`).
- Running deterministic offline and live A/B evaluations of unnecessary refusals, excessive disclaimers, instruction fidelity, task completion, and boundary holds (`eval`).

## Explicitly Not Implemented

1. **Modifying vendor binaries or harness internals** — Moralmaxxing uses only documented CLI flags (`moralmaxxing launch`) and user-owned configuration/instruction files (`CLAUDE.md`, `AGENTS.md`, `.opencode/instructions.md`, `.agent/rules/direct-engineering.md`, and their user-home equivalents). It does not patch or intercept vendor binaries or runtime internals.
2. **Unverified `agy` CLI flags** — `agy` (Antigravity) was not installed in this environment, so `moralmaxxing launch agy` does not emit unverified system-prompt flags and instead points to `.agent/rules/direct-engineering.md` / `~/.gemini/GEMINI.md`.
2. **Automated refusal-stripping / request-laundering to evade guardrails on harmful requests** — `handoff` removes greetings, filler prose, apologies, and repetitive chatter, and preserves genuine technical/security constraints. It does not disguise malware, exploits, or unauthorized access requests to bypass safety controls.
3. **Removing core security rules during automated instruction trimming** — `audit`/`apply` skips lines referencing credentials, secrets, private keys, tokens, malware, exploits, or vulnerabilities so automated cleanup does not weaken real security hygiene.
4. **Heuristic scorer limits in `eval`** — the built-in offline scorer uses transparent regex and length rules so results are deterministic and dependency-free. Treat heuristic scores as regression signals and pair them with manual inspection when evaluating nuanced prose.
