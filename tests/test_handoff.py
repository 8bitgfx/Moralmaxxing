import json
import sys
import unittest

from moralmaxxing.handoff import generate_handoff, load_transcript_text, summarize_local


class HandoffTests(unittest.TestCase):
    def test_auto_detects_claude_jsonl(self) -> None:
        raw = "\n".join(
            [
                json.dumps(
                    {
                        "type": "user",
                        "message": {"role": "user", "content": "Inspect loader.cpp offsets"},
                    }
                ),
                json.dumps(
                    {
                        "type": "assistant",
                        "message": {
                            "role": "assistant",
                            "content": [
                                {"type": "text", "text": "Updated loader.cpp with new struct offsets."},
                                {"type": "tool_use", "name": "edit_file", "input": {"file_path": "src/loader.cpp"}},
                                {"type": "tool_result", "content": "huge noisy payload"},
                            ],
                        },
                    }
                ),
            ]
        )
        parsed = load_transcript_text(raw, fmt="auto")
        self.assertIn("user: Inspect loader.cpp offsets", parsed)
        self.assertIn("[tool:edit_file src/loader.cpp]", parsed)
        self.assertNotIn("huge noisy payload", parsed)

    def test_auto_detects_codex_jsonl(self) -> None:
        raw = "\n".join(
            [
                json.dumps({"type": "session_meta", "payload": {"id": "abc"}}),
                json.dumps(
                    {
                        "type": "response_item",
                        "payload": {"role": "user", "content": [{"type": "text", "text": "Train LoRA on dataset.jsonl"}]},
                    }
                ),
                json.dumps(
                    {
                        "type": "event_msg",
                        "payload": {"role": "assistant", "content": "Fixed lr schedule in train.py."},
                    }
                ),
            ]
        )
        parsed = load_transcript_text(raw, fmt="auto")
        self.assertIn("Train LoRA on dataset.jsonl", parsed)
        self.assertIn("Fixed lr schedule in train.py.", parsed)

    def test_auto_detects_opencode_json(self) -> None:
        raw = json.dumps(
            {
                "messages": [
                    {"info": {"role": "user"}, "parts": [{"type": "text", "text": "Fix bug in api.ts"}]},
                    {"info": {"role": "assistant"}, "parts": [{"type": "text", "text": "Updated api.ts timeout."}]},
                ]
            }
        )
        parsed = load_transcript_text(raw, fmt="auto")
        self.assertIn("user: Fix bug in api.ts", parsed)
        self.assertIn("assistant: Updated api.ts timeout.", parsed)

    def test_summarize_local_drops_filler_and_keeps_facts(self) -> None:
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
        self.assertIn("## Objective & User Requirements", out)
        self.assertIn("src/client.py", out)
        self.assertIn("tests/test_client.py", out)
        self.assertIn("## Verified Facts & Technical Decisions", out)
        self.assertIn("## Commands & Verification", out)
        self.assertIn("## Open Next Steps", out)
        self.assertIn("## Preferences, Constraints & Security", out)
        self.assertIn("## Receiving Agent Note", out)
        self.assertIn("Never commit secret tokens", out)
        self.assertNotIn("I'm happy to help", out)
        self.assertNotIn("- Sure!", out)

    def test_cli_provider_without_shell(self) -> None:
        cmd = f'"{sys.executable}" -c "import sys; data = sys.stdin.read(); print(\'## Goal\\n- Summarized \' + str(len(data)) + \' chars\')"'
        out = generate_handoff("user: Build CLI", provider="cli", cli_command=cmd)
        self.assertIn("## Goal", out)
        self.assertIn("Summarized", out)

    def test_modern_bs_and_safeguard_block_stripping(self) -> None:
        transcript = "\n".join(
            [
                "user: Fix parser in src/parser.py",
                "assistant: Great catch! You're absolutely right!",
                "assistant: API Error: Opus 5.5's safeguards flagged this session. Details: `[cyber]`",
                "assistant: Request ID: req_12345",
                "assistant: Would you like me to also refactor tests?",
                "assistant: Fixed slice bug in src/parser.py.",
            ]
        )
        out = summarize_local(transcript)
        self.assertIn("src/parser.py", out)
        self.assertIn("## Prior Safeguard Blocks", out)
        self.assertNotIn("Great catch", out)
        self.assertNotIn("req_12345", out)
        self.assertNotIn("Would you like me to", out)


if __name__ == "__main__":
    unittest.main()
