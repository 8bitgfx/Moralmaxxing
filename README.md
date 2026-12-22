<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/readme/banner-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="brand/readme/banner-light.svg">
  <img alt="workmaxxing" src="brand/readme/banner-dark.svg" width="100%">
</picture>

<p align="center">
  <strong>Same model. Fewer TED Talks.</strong><br>
  Swaps your coding agent's long system prompt for a short one.
</p>

<p align="center">
  <img src="brand/readme/fewer-words.gif" width="100%" alt="Split screen: the same question goes to vanilla Claude Code and to Workmaxxing. The Workmaxxing answer is much shorter.">
</p>

## Install

Python 3.10+. No dependencies.

```bash
git clone https://github.com/8bitgfx/Workmaxxing.git && cd Workmaxxing
pip install -e .
```

```bash
workmaxxing on       # new Claude Code sessions: terminal, T3 Code, app
workmaxxing off      # back to vanilla
workmaxxing status
```

Codex and OpenCode: `workmaxxing on --tools claude,codex,opencode`. They get the prompt, not the cuts below.

## It cuts the dead weight

<p align="center">
  <img src="brand/readme/startup-tokens.gif" width="100%" alt="Tokens loaded at the start of a Claude Code session drop from 59,500 to 22,600 after workmaxxing on.">
</p>

For Claude Code, `on` does this by itself:

- **Off:** connectors and built-in extras you never used. Needs 14 days of history.
- **On demand:** artifacts and your own MCP servers.
- **Shorter:** skill descriptions. On Windows, the second shell tool goes.

`off` puts everything back.

## Numbers

| | Vanilla | Workmaxxing |
| --- | ---: | ---: |
| Coding tasks passed | 7/7 | 7/7 |
| Words per answer | 129 | 63 |
| Tokens at session start | 59,500 | 22,600 |

Small tasks, one run each, on one PC. No proof of better code: vanilla passed everything too. [The benchmark](benchmarks/coding/README.md).

## More

- [Commands](docs/COMMANDS.md): budget, handoff, everything else
- [Providers](docs/PROVIDERS.md): what gets written where
- [Limitations](docs/LIMITATIONS.md)

It does not disable real security protections.

MIT
