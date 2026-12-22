---
description: Set up your coding agents to do less - shorter answers, fewer tools loaded, less output read (or change it, undo it, hand a thread off clean).
---

Use the `workmaxxing` CLI for: $ARGUMENTS

`on`, `off` and `status` are the commands. With no arguments: `on`. Workmaxxing **configures the user's own coding agents to do less**: how they talk, what they load, what they read. The custom prompt is one part of it.

1. Run it, do not imitate it: `workmaxxing on`, then `workmaxxing status`.
2. Done means `status` says `[on]`, so every new session has it with nothing left for the user to do. If it says `OFF`, fix it.
3. The user asked for it and `off` undoes it, so go ahead without asking again.
4. Change the rules: edit `~/.workmaxxing/config.json`, then step 1. Show them: `workmaxxing prompt show`.
5. Cut MCP servers, plugins and skills this folder does not need: `workmaxxing budget --live`, then `--off` what the user picks.
6. Turn it off: `workmaxxing off`.
7. Clean handoff: `workmaxxing t3-handoff --project . --start`, or `workmaxxing handoff --latest --copy`.

Only new sessions use the new setup.
