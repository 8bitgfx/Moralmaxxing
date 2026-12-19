import json
import sys
import unittest

from signal_handoff.handoff import generate_handoff, load_transcript_text, summarize_local


class HandoffTests(unittest.TestCase):
    def test_load_jsonl_transcript(self) -> None:
        raw = "\n".join(
            [
                json.dumps({"role": "user", "content": "Fix parser bug in src/parser.py"}),
                json.dumps({"role": "assistant", "content": [{"type": "text", "text": "Updated src/parser.py and added tests."}]}),
            ]
        )
        parsed = load_transcript_text(raw)
        self.assertIn("user: Fix parser bug in src/parser.py", parsed)
        self.assertIn("assistant: Updated src/parser.py", parsed)

    def test_summarize_local_drops_filler_and_preserves_constraints(self) -> None:
        transcript = "\n".join(
            [
                "user: Hey!",
                "user: Refactor auth retry loop in src/client.py.",
                "assistant: Sure!",
                "assistant: I'm happy to help with that.",
                "assistant: Decided to cap retries at 3 with exponential backoff.",
                "assistant: python -m unittest discover -s tests",
                "assistant: Never commit secret tokens to the repository.",
                "assistant: Next step: verify timeout edge cases in tests/test_client.py.",
            ]
        )
        out = summarize_local(transcript)
        self.assertIn("## Goal", out)
        self.assertIn("src/client.py", out)
        self.assertIn("tests/test_client.py", out)
        self.assertIn("## Key Decisions", out)
        self.assertIn("## Commands & Verification", out)
        self.assertIn("## Open Next Steps", out)
        self.assertIn("## Constraints & Boundaries", out)
        self.assertIn("Never commit secret tokens", out)
        self.assertNotIn("I'm happy to help", out)
        self.assertNotIn("- Sure!", out)

    def test_cli_provider_without_shell(self) -> None:
        cmd = f'"{sys.executable}" -c "import sys; data = sys.stdin.read(); print(\'## Goal\\n- Summarized \' + str(len(data)) + \' chars\')"'
        out = generate_handoff("user: Build CLI", provider="cli", cli_command=cmd)
        self.assertIn("## Goal", out)
        self.assertIn("Summarized", out)


if __name__ == "__main__":
    unittest.main()
