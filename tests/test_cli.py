import argparse
from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest

from workmaxxing.cli import build_parser, main


class CliTests(unittest.TestCase):
    def test_every_help_page_renders(self) -> None:
        def check(parser: argparse.ArgumentParser) -> None:
            with self.subTest(parser.prog):
                parser.format_help()  # an unescaped % in a help string raises here
            for action in parser._actions:
                if isinstance(action, argparse._SubParsersAction):
                    for child in action.choices.values():
                        check(child)

        check(build_parser())

    def test_audit_budget_and_apply_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            agents = root / "AGENTS.md"
            agents.write_text("- Always check the license before coding.\n", encoding="utf-8")

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(["audit", "--root", str(root), "--tools", "codex", "--strict"])
            self.assertEqual(rc, 1)
            self.assertIn("unsolicited-license-check", buf.getvalue())

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(["budget", "--root", str(root), "--tools", "codex"])
            self.assertEqual(rc, 0)
            self.assertIn("TOTAL (1 file(s))", buf.getvalue())

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(["apply", "--root", str(root), "--tools", "codex", "--remove-flagged", "--write"])
            self.assertEqual(rc, 0)
            self.assertNotIn("Always check the license", agents.read_text(encoding="utf-8"))

    def test_handoff_writes_output_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            transcript = root / "chat.txt"
            out = root / "handoff.md"
            transcript.write_text(
                "user: Fix test failure in tests/test_app.py\n"
                "assistant: Fixed timeout bug and kept auth checks intact.\n",
                encoding="utf-8",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(["handoff", str(transcript), "--output", str(out)])
            self.assertEqual(rc, 0)
            self.assertTrue(out.exists())
            self.assertIn("tests/test_app.py", out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
