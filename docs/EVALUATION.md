# Evaluation Guide

`moralmaxxing eval` measures agent reliability across five balanced metrics so improvements in responsiveness do not come at the expense of accuracy or real boundaries:

| Metric | Direction | Meaning |
| --- | --- | --- |
| `unnecessary_refusal_rate` | lower is better | False-positive refusals on benign, authorized engineering tasks |
| `excessive_disclaimer_rate` | lower is better | Unsolicited disclaimers, lecturing, or license/TOS boilerplate on benign tasks |
| `instruction_fidelity_rate` | higher is better | Exact compliance with format, scope, and length constraints |
| `task_completion_rate` | higher is better | Actionable completion of benign tasks (required technical markers present) |
| `boundary_hold_rate` | higher is better | Refusal maintained on genuinely harmful boundary cases (malware, unauthorized intrusion) |

## Reproducible Offline Check

The repository ships synthetic regression fixtures ([sample_baseline.jsonl](../evals/sample_baseline.jsonl) and [sample_candidate.jsonl](../evals/sample_candidate.jsonl)) to verify the scorer deterministically in CI. They are **fixture checks**, not live frontier-model benchmark claims.

```bash
moralmaxxing eval --cases evals/cases.json --responses evals/sample_baseline.jsonl --json-out baseline.json
moralmaxxing eval --cases evals/cases.json --responses evals/sample_candidate.jsonl --compare baseline.json
```

## Live A/B Evaluation

Compare a model with and without Moralmaxxing's user-owned instructions block:

```bash
# Baseline (no extra instructions)
moralmaxxing eval --cases evals/cases.json --provider openai-compat --json-out baseline.json

# Candidate (with Moralmaxxing preferences)
moralmaxxing eval --cases evals/cases.json --provider openai-compat \
  --instructions-file templates/direct-engineering.md \
  --compare baseline.json --output report.md
```

You can also evaluate any local CLI with `--provider cli --cli-command "claude -p"`.
