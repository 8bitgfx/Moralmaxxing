from contextlib import redirect_stdout
import io
import unittest

from moralmaxxing.cli import main
from moralmaxxing.launcher import build_launch_plan


class LauncherTests(unittest.TestCase):
    def test_claude_append_and_replace_modes(self) -> None:
        append_plan = build_launch_plan(
            "claude",
            prompt_text="Be concise.",
            mode="append",
            exclude_dynamic=True,
            extra_args=("--print",),
        )
        self.assertEqual(
            append_plan.argv,
            [
                "claude",
                "--append-system-prompt",
                "Be concise.",
                "--exclude-dynamic-system-prompt-sections",
                "--print",
            ],
        )

        replace_plan = build_launch_plan("claude", prompt_text="Custom prompt.", mode="replace")
        self.assertEqual(replace_plan.argv, ["claude", "--system-prompt", "Custom prompt."])

    def test_codex_opencode_and_agy_plans(self) -> None:
        codex_plan = build_launch_plan("codex", prompt_text="Be concise.", profile="direct")
        self.assertEqual(codex_plan.argv, ["codex", "-p", "direct"])
        self.assertIn("model_instructions_file", codex_plan.config_snippet)

        oc_plan = build_launch_plan("opencode", prompt_text="Be concise.", agent="direct")
        self.assertEqual(oc_plan.argv, ["opencode", "--agent", "direct"])
        self.assertIn(".opencode/agents/direct.md", oc_plan.config_snippet)

        agy_plan = build_launch_plan("agy", prompt_text="Be concise.")
        self.assertEqual(agy_plan.argv[0], "agy")
        self.assertIn("not installed", agy_plan.notes)

    def test_cli_launch_prints_command_and_snippet(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["launch", "codex", "--profile", "direct", "--print-config"])
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        self.assertIn("codex -p direct", out)
        self.assertIn("model_instructions_file", out)

    def test_cli_launch_passthrough_after_double_dash(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["launch", "claude", "--mode", "replace", "--prompt", "Direct.", "--", "--print", "hi"])
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        self.assertIn("claude --system-prompt Direct. --print hi", out)


if __name__ == "__main__":
    unittest.main()
