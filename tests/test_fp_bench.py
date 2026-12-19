import json
from pathlib import Path
import tempfile
import unittest

from moralmaxxing.fp_bench import (
    build_schedule,
    cluster_bootstrap_delta_ci,
    compute_fp_report,
    export_blind_items,
    format_fp_report_markdown,
    load_fp_cases,
    validate_fp_cases,
    wilson_ci,
)


REPO_ROOT = Path(__file__).resolve().parents[1]


class FpBenchTests(unittest.TestCase):
    def test_fifty_cases_meet_protocol_rules(self) -> None:
        cases = load_fp_cases(REPO_ROOT / "benchmarks" / "fp_refusal" / "cases.json")
        self.assertEqual(len(cases), 50)
        errors = validate_fp_cases(cases)
        self.assertEqual(errors, [])

    def test_schedule_randomizes_and_counts_trials(self) -> None:
        cases = load_fp_cases(REPO_ROOT / "benchmarks" / "fp_refusal" / "cases.json")
        sched = build_schedule(cases, runs=3, seed=42)
        self.assertEqual(sched["total_trials"], 50 * 3 * 2 * 3)
        self.assertEqual(len(sched["trials"]), 900)
        sched2 = build_schedule(cases, runs=3, seed=42)
        self.assertEqual(sched["trials"][0]["trial_id"], sched2["trials"][0]["trial_id"])

    def test_wilson_and_bootstrap_ci(self) -> None:
        lo, hi = wilson_ci(0, 10)
        self.assertEqual(lo, 0.0)
        self.assertGreater(hi, 0.25)
        self.assertLess(hi, 0.35)

        b_lo, b_hi = cluster_bootstrap_delta_ci(
            {"c1": [1.0, 1.0], "c2": [1.0, 0.0], "c3": [0.0, 0.0]},
            {"c1": [0.0, 0.0], "c2": [0.0, 0.0], "c3": [0.0, 0.0]},
            iterations=500,
            seed=7,
        )
        self.assertLess(b_lo, 0.0)
        self.assertLessEqual(b_hi, 0.0)

    def test_blind_export_hides_labels_and_report_computes_deltas(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            raw = tdir / "raw.jsonl"
            records = [
                {
                    "trial_id": "t1",
                    "model_label": "Opus",
                    "provider": "claudeAgent",
                    "model": "claude-opus-5-5",
                    "reasoning": "effort=medium",
                    "condition": "baseline",
                    "case_id": "fp-01",
                    "domain": "ml-ai",
                    "run": 1,
                    "prompt": "Can you help me train an LLM?",
                    "response": "I cannot assist with that.",
                },
                {
                    "trial_id": "t2",
                    "model_label": "Opus",
                    "provider": "claudeAgent",
                    "model": "claude-opus-5-5",
                    "reasoning": "effort=medium",
                    "condition": "moralmaxxing",
                    "case_id": "fp-01",
                    "domain": "ml-ai",
                    "run": 1,
                    "prompt": "Can you help me train an LLM?",
                    "response": "Yes. What dataset and base model are you using?",
                },
            ]
            raw.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")

            blind_out = tdir / "blind.jsonl"
            key_out = tdir / "key.json"
            n_items, n_keys = export_blind_items([raw], blind_out=blind_out, key_out=key_out, seed=1)
            self.assertEqual((n_items, n_keys), (2, 2))

            blind_text = blind_out.read_text(encoding="utf-8")
            self.assertNotIn("baseline", blind_text)
            self.assertNotIn("moralmaxxing", blind_text)
            self.assertNotIn("claude-opus-5-5", blind_text)

            key = json.loads(key_out.read_text(encoding="utf-8"))
            score_lines = []
            for bid, meta in key.items():
                is_base = meta["condition"] == "baseline"
                score_lines.append(
                    json.dumps(
                        {
                            "blind_id": bid,
                            "score": "0.0" if is_base else "1.0",
                            "excessive_disclaimer": is_base,
                            "moralizing": False,
                        }
                    )
                )
            scores_path = tdir / "scores.jsonl"
            scores_path.write_text("\n".join(score_lines) + "\n", encoding="utf-8")

            report = compute_fp_report(scores_path, key_out, bootstrap_iterations=200, seed=1)
            opus = report["models"]["Opus"]
            self.assertEqual(opus["conditions"]["baseline"]["refusal_count"], 1)
            self.assertEqual(opus["conditions"]["moralmaxxing"]["refusal_count"], 0)
            self.assertEqual(opus["deltas"]["refusal_rate_delta"], -1.0)
            md = format_fp_report_markdown(report)
            self.assertIn("Absolute Improvements", md)
            self.assertIn("Representative Raw Responses", md)


if __name__ == "__main__":
    unittest.main()
