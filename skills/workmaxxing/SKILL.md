---
name: workmaxxing
description: Configures the user's coding agents to do less - shorter answers, fewer tools loaded, less output read. Claude Code, Codex, OpenCode, Antigravity. Use whenever the user says workmaxxing or /workmaxxing, asks to install, set up, change or undo it, wants agents that talk less, cost less or load less, or complains that an agent is wordy, stalls or gets lazy.
---

# Workmaxxing

**What it is:** a configurator for the user's own coding agents, so they do less of what nobody asked for. One command sets four things, all through settings the CLIs document:

| It configures | How |
| --- | --- |
| How the agent talks and works | A custom agent the user can edit, `MMSystemPrompt`: answer first, look things up, finish the job |
| What loads at the start | Connectors and tools the user never used go off. Artifacts and their MCP servers load on demand. Skill descriptions get short |
| What it reads | A rule to print only the lines it needs, not whole logs |
| The user's instruction files | Filler lines come out, with a backup |

The custom agent runs in place of the CLI's default prompt. That is one of the four parts, not the whole tool. The CLI, the model, its permissions and its safety training stay as they are.

## Rules

1. **Run the tool.** Do not imitate it by hand or only describe it.
2. **Set it up for every new session,** with nothing left for the user to start, paste or click. Lines in `CLAUDE.md` alone do not do that job.
3. **The user asked, so go ahead.** It is their config, and `workmaxxing off` undoes it.
4. **Keep the user's wording.** Change a rule only when they ask.
5. **Done means `status` says `[on]`.** If something they asked for says `OFF`, fix it. If you cannot, say that first.

## Do it

```bash
workmaxxing on        # Claude Code. Others: --tools claude,codex,opencode
workmaxxing status    # must say [on]
```

Claude Code covers the terminal, T3 Code and the app. Codex and OpenCode have a default switch too. Antigravity only gets added rules (`setup --tools agy --write`); say so. An account with its own config folder (`CLAUDE_CONFIG_DIR`) is not covered.

Only new sessions use the new setup. This one stays as it started.

## Cut the rest of the context

`on` does this by itself: never-used connectors and extras go off, artifacts and the user's own MCP servers load only when needed. Tell the user what it printed. To bring something back: `workmaxxing budget --everywhere --on name`.

By hand: MCP servers, plugins and skills are the biggest cost. `workmaxxing budget --live` measures each one and counts its real use. Show the user the list, and switch off what they pick: `workmaxxing budget --off name,name` for this folder, with `--everywhere` for all (`--on` brings it back). For a server they do use: `--lazy name` loads its tools only when needed.

## Change the rules

Edit `~/.workmaxxing/config.json` (`base_principles`, and `extra_rules` per CLI), then run `workmaxxing on` again. For a prompt written from scratch: `workmaxxing prompt set --file <path> --write`; a later `on` goes back to config.json.

See what is active: `workmaxxing prompt show`. What instruction files cost: `workmaxxing budget --scope all`.

## Off

`workmaxxing off` puts the user's setup back as it was. `workmaxxing uninstall --write` removes everything.

## Handoff

When a thread is long and full of filler, carry the facts to a clean one:

```bash
workmaxxing t3-handoff --project . --start    # newest T3 Code thread
workmaxxing handoff --latest --copy           # newest CLI transcript
```

It does not patch vendor binaries, and leaves rules about secrets, credentials and malware alone.
