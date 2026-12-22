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

## 2026-12-22, the numbers in the main README, both setups in the same run

| Setup | Passed | Words in the answer |
| --- | --- | --- |
| Vanilla | 7/7 | 129 |
| Installed | 7/7 | 63 |

1 run of each task. The GIF shows the `pushback` task of this run, word for word.
