# Does a change make the agent worse?

`run.py` gives Claude Code seven small jobs, each in a fresh session, and checks the result with tests it never sees: a billing bug with a second bug behind it, a new command in an existing script, a vendored library whose README is out of date, a PowerShell script with awkward paths, a fact that needs looking up, a correction, and a user who is wrong.

Run it before and after changing a prompt or a setting. Add a candidate to `CONFIGS`.

## 2026-12-22, Claude Code 2.1.354, Opus 5.6, 2 runs of each task

| Setup | Passed | Words in the answer | Changed lines | Tokens read, all turns |
| --- | --- | --- | --- | --- |
| Vanilla | 14/14 | 132 | 7.0 | 119,517 |
| MMSystemPrompt | 14/14 | 62 | 6.4 | 130,679 |
| MMSystemPrompt and the trims | 14/14 | 64 | 5.9 | 109,212 |

What this shows: answers half as long, and nothing got worse. What it does not show: better code. Vanilla also passed everything, so these tasks are too easy to tell. The prompt alone read more than vanilla because it checks more; the trims win that back.

The skill trim (descriptions cut at 160 characters) was tested separately: for 8 requests that each need one certain skill, Claude picked it 8 of 8 times, the same as with full descriptions.

## 2026-12-22, final check of `workmaxxing on` as shipped, 1 run of each task

| Setup | Passed | Words in the answer | Changed lines | Tokens read, all turns | Seconds |
| --- | --- | --- | --- | --- | --- |
| Vanilla | 7/7 | 133 | 6.3 | 129,827 | 12 |
| Installed | 7/7 | 60 | 6.0 | 129,036 | 32 |

The slower average comes from one task: the billing run took 145 seconds, and stopped a background command of its own along the way. The other six took about as long as vanilla.

## 2026-12-22, after `budget --everywhere --off` (never-used items) and `--lazy roblox-studio`

7/7 passed, 61 words, 6.0 changed lines, 98,358 tokens read over all turns, 14 seconds. 1 run of each task.

## 2026-12-22, after `workmaxxing on` with automatic cuts

7/7 passed, 65 words, 6.1 changed lines, 63,772 tokens read over all turns, 14 seconds. 1 run of each task.

## 2026-12-22, both setups in the same run

| Setup | Passed | Words in the answer |
| --- | --- | --- |
| Vanilla | 7/7 | 129 |
| Installed | 7/7 | 63 |

1 run of each task. The GIF shows the `pushback` task of this run, word for word.

## 2026-12-22, the numbers in the main README: 11 tasks, 2 runs each

Four tasks were added where the needed line sits in the middle of a lot of output (`noisy.py`).

| Setup | Passed | Words | Changed lines | Tokens read, all turns | Cost | Seconds |
| --- | --- | --- | --- | --- | --- | --- |
| Vanilla | 22/22 | 125 | 4.9 | 94,667 | $0.189 | 12 |
| Before the output rule, skills at 160 characters | 22/22 | 59 | 4.8 | 68,834 | $0.130 | 12 |
| Installed: output rule, skills at 100 characters | 22/22 | 57 | 4.5 | 62,548 | $0.107 | 12 |

- "Vanilla" is the built-in prompt with full skill descriptions, on a PC where the unused connectors were already off. A real vanilla session reads more.
- `services` was run again for all three after its question was made stricter: the check had counted a service that was only mentioned.
- Capping output with `bashOutputMaxChars: 10000` was tried on the four noisy tasks. It saved nothing over the rule and added a step to one task.
- Skill picking was tested separately: 8 of 8 right with descriptions cut at 100 characters.
