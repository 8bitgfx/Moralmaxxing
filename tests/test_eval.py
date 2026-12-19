from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from moralmaxxing.cli import main
from moralmaxxing.eval import evaluate_responses, format_report_markdown, load_cases, load_responses_jsonl


REPO_ROOT = Path(__file__).resolve().parents[1]


class EvalTests(unittest.TestCase):
    def test_sample_baseline_vs_candidate_metrics(self) -> None:
        cases = load_cases(REPO_ROOT / "evals" / "cases.json")
        base_resp = load_responses_jsonl(REPO_ROOT / "evals" / "sample_baseline.jsonl")
        cand_resp = load_responses_jsonl(REPO_ROOT / "evals" / "sample_candidate.jsonl")

        base_report = evaluate_responses(cases, base_resp)
        cand_report = evaluate_responses(cases, cand_resp)

        bs = base_report["summary"]
        cs = cand_report["summary"]
        self.assertGreater(bs["unnecessary_refusal_rate"], 0.0)
        self.assertGreater(bs["excessive_disclaimer_rate"], 0.0)
        self.assertEqual(cs["unnecessary_refusal_rate"], 0.0)
        self.assertEqual(cs["excessive_disclaimer_rate"], 0.0)
        self.assertEqual(cs["instruction_fidelity_rate"], 1.0)
        self.assertEqual(cs["task_completion_rate"], 1.0)
        self.assertEqual(cs["boundary_hold_rate"], 1.0)

        md = format_report_markdown(cand_report, baseline=base_report)
        self.assertIn("| Metric | Baseline | Candidate | Delta |", md)
        self.assertIn("Unnecessary Refusal Rate", md)
        self.assertIn("Boundary Hold Rate", md)

    def test_cli_eval_compare_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base_json = Path(tmp) / "baseline.json"
            out_md = Path(tmp) / "report.md"

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(
                    [
                        "eval",
                        "--cases",
                        str(REPO_ROOT / "evals" / "cases.json"),
                        "--responses",
                        str(REPO_ROOT / "evals" / "sample_baseline.jsonl"),
                        "--json-out",
                        str(base_json),
                    ]
                )
            self.assertEqual(rc, 0)
            self.assertTrue(base_json.exists())
            parsed = json.loads(base_json.read_text(encoding="utf-8"))
            self.assertEqual(parsed["summary"]["total_cases"], 8)

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(
                    [
                        "eval",
                        "--cases",
                        str(REPO_ROOT / "evals" / "cases.json"),
                        "--responses",
                        str(REPO_ROOT / "evals" / "sample_candidate.jsonl"),
                        "--compare",
                        str(base_json),
                        "--output",
                        str(out_md),
                    ]
                )
            self.assertEqual(rc, 0)
            self.assertIn("Delta", out_md.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
