<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/readme/banner-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="brand/readme/banner-light.svg">
  <img alt="workmaxxing" src="brand/readme/banner-dark.svg" width="100%">
</picture>

<p align="center">
  <strong>Same model. Fewer TED Talks.</strong><br>
  One command makes Claude Code answer shorter, start lighter and cost less.
</p>

```bash
workmaxxing on
```

| It changes | From | To |
| --- | --- | --- |
| **How it talks** | Lectures, "you're right", license checks | The answer, then it stops |
| **What it loads** | Every connector, tool and skill, every session | What you use. The rest on demand |
| **What it reads** | Whole logs and files | Only the lines it needs |

`workmaxxing off` undoes it.

<p align="center">
  <img src="brand/readme/fewer-words.gif" width="100%" alt="Split screen: the same question goes to vanilla Claude Code and to Workmaxxing. Vanilla answers in 122 words, Workmaxxing in 47.">
</p>

## Does it work?

| Average per task | Vanilla | Workmaxxing |
| --- | ---: | ---: |
| Tasks passed | 22/22 | 22/22 |
| Words in the answer | 125 | 57 |
| Tokens read | 94,667 | 62,548 |
| Cost | $0.19 | $0.11 |

11 small coding tasks, two runs each, one PC. It is shorter and cheaper. It is not proven to write better code: vanilla passed everything too. [Benchmark](benchmarks/coding/README.md)

<p align="center">
  <img src="brand/readme/startup-tokens.gif" width="100%" alt="Tokens loaded before you type a word drop from 59,500 to 19,800 after workmaxxing on.">
</p>

## Install

Python 3.10+, nothing else.

```bash
git clone https://github.com/8bitgfx/Workmaxxing.git && cd Workmaxxing
pip install -e .
workmaxxing on       # every new Claude Code session: terminal, T3 Code, app
```

Codex and OpenCode get the short prompt too: `workmaxxing on --tools claude,codex,opencode`.

## Good to know

- **It checks what you use first.** It counts your last 30 days of sessions and only switches off connectors and tools you never touched. Get one back: `workmaxxing budget --everywhere --on name`.
- **See what costs what:** `workmaxxing budget --live`.
- **It does not disable real security protections.**

More: [all commands](docs/COMMANDS.md) · [what it writes where](docs/PROVIDERS.md) · [limits](docs/LIMITATIONS.md)

MIT
