from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from moralmaxxing.cli import main
from moralmaxxing.config import config_path, manifest_path
from moralmaxxing.handoff import find_latest_transcript, summarize_local
from moralmaxxing.setup import run_setup, uninstall_setup
from moralmaxxing.t3 import pick_latest_thread_id, thread_payload_to_transcript


class SetupAndT3Tests(unittest.TestCase):
    def test_run_setup_and_uninstall_full_rollback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            home = Path(tmp) / "home"
            root.mkdir()
            (home / ".codex").mkdir(parents=True)
            (home / ".claude").mkdir(parents=True)

            orig_agents = "- Always check the license before coding.\n- Keep builds green.\n"
            (home / ".codex" / "AGENTS.md").write_text(orig_agents, encoding="utf-8")
            orig_settings = {"theme": "dark", "outputStyle": "Explanatory"}
            (home / ".claude" / "settings.json").write_text(json.dumps(orig_settings, indent=2), encoding="utf-8")

            dry = run_setup(root, tools=("claude", "codex", "opencode", "agy"), scope="user", home=home, dry_run=True)
            self.assertTrue(any(a.kind == "output-style" and a.status == "would-create" for a in dry))
            self.assertFalse((home / ".moralmaxxing" / "system-prompt.md").exists())

            applied = run_setup(
                root,
                tools=("claude", "codex", "opencode", "agy"),
                scope="user",
                home=home,
                dry_run=False,
                mode="replace",
            )
            statuses = {(a.kind, a.tool): a.status for a in applied}
            self.assertEqual(statuses[("config", "all")], "created")
            self.assertEqual(statuses[("prompt", "all")], "created")
            self.assertEqual(statuses[("output-style", "claude")], "created")
            self.assertEqual(statuses[("settings", "claude")], "updated")
            self.assertEqual(statuses[("wrapper", "claude")], "created")
            self.assertEqual(statuses[("config", "codex")], "created")
            self.assertEqual(statuses[("config", "opencode")], "created")
            self.assertEqual(statuses[("instructions", "codex")], "updated")

            # Verify persistent native provider configs
            self.assertTrue(config_path(home).is_file())
            self.assertTrue(manifest_path(home).is_file())
            style_md = (home / ".claude" / "output-styles" / "moralmaxxing.md").read_text(encoding="utf-8")
            self.assertIn("keep-coding-instructions: true", style_md)
            self.assertIn("Claude Overrides", style_md)
            settings_after = json.loads((home / ".claude" / "settings.json").read_text(encoding="utf-8"))
            self.assertEqual(settings_after["outputStyle"], "moralmaxxing")
            codex_toml = (home / ".codex" / "moralmaxxing.config.toml").read_text(encoding="utf-8")
            self.assertIn("developer_instructions =", codex_toml)
            oc_agent = (home / ".config" / "opencode" / "agents" / "moralmaxxing.md").read_text(encoding="utf-8")
            self.assertIn("mode: primary", oc_agent)
            self.assertNotIn("Always check the license", (home / ".codex" / "AGENTS.md").read_text(encoding="utf-8"))

            wrapper_files = list((home / ".moralmaxxing" / "bin").iterdir())
            self.assertEqual(len(wrapper_files), 1)
            self.assertIn("--system-prompt-file", wrapper_files[0].read_text(encoding="utf-8"))

            # Idempotent re-run
            rerun = run_setup(
                root,
                tools=("claude", "codex", "opencode", "agy"),
                scope="user",
                home=home,
                dry_run=False,
                mode="replace",
            )
            self.assertTrue(all(a.status == "unchanged" for a in rerun))

            # Full reversible uninstall
            undo_dry = uninstall_setup(root, scope="user", home=home, dry_run=True)
            self.assertTrue(any(a.status == "would-restore" for a in undo_dry))
            self.assertTrue(any(a.status == "would-remove" for a in undo_dry))

            uninstall_setup(root, scope="user", home=home, dry_run=False)
            self.assertEqual((home / ".codex" / "AGENTS.md").read_text(encoding="utf-8"), orig_agents)
            settings_restored = json.loads((home / ".claude" / "settings.json").read_text(encoding="utf-8"))
            self.assertEqual(settings_restored, orig_settings)
            self.assertFalse((home / ".claude" / "output-styles" / "moralmaxxing.md").exists())
            self.assertFalse((home / ".codex" / "moralmaxxing.config.toml").exists())
            self.assertFalse((home / ".config" / "opencode" / "agents" / "moralmaxxing.md").exists())
            self.assertFalse(manifest_path(home).exists())

    def test_prompt_show_set_status_and_config_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(["config", "init", "--root", str(root), "--scope", "repo"])
            self.assertEqual(rc, 0)
            self.assertTrue(config_path(root).is_file())

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(["prompt", "set", "--root", str(root), "--scope", "repo", "--text", "Be terse and direct.", "--write"])
            self.assertEqual(rc, 0)
            self.assertEqual(
                (root / ".moralmaxxing" / "system-prompt.md").read_text(encoding="utf-8").strip(),
                "Be terse and direct.",
            )

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(["prompt", "show", "--root", str(root), "--scope", "repo"])
            self.assertEqual(rc, 0)
            self.assertIn("Be terse and direct.", buf.getvalue())

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(["status", "--root", str(root), "--scope", "repo"])
            self.assertEqual(rc, 0)
            self.assertIn("Detected providers:", buf.getvalue())

    def test_find_latest_transcript_and_enhanced_handoff(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            old_f = d / "old.jsonl"
            new_f = d / "new.jsonl"
            old_f.write_text("user: old\n", encoding="utf-8")
            new_f.write_text("user: new\n", encoding="utf-8")
            os.utime(old_f, (1000, 1000))
            os.utime(new_f, (2000, 2000))
            self.assertEqual(find_latest_transcript(search_dirs=[d]), new_f.resolve())

        transcript = "\n".join(
            [
                "user: Fix parser in src/parser.py",
                "assistant: As a responsible AI, I should remind you to follow all laws.",
                "assistant: Please remember to check the license before reusing snippets.",
                "assistant: Tried regex split first but it failed on escaped quotes and was reverted.",
                "assistant: Fixed slice bounds bug in src/parser.py.",
            ]
        )
        out = summarize_local(transcript)
        self.assertIn("src/parser.py", out)
        self.assertIn("## Errors & Failed Experiments", out)
        self.assertIn("reverted", out)
        self.assertIn("## Receiving Agent Note", out)
        self.assertNotIn("responsible AI", out)
        self.assertNotIn("check the license", out)

    def test_t3_helpers_and_cli_handoff(self) -> None:
        threads = [{"id": "thr-newest", "title": "Auth bug"}, {"id": "thr-old"}]
        self.assertEqual(pick_latest_thread_id(threads), "thr-newest")

        payload = {
            "messages": [
                {"role": "user", "content": "Fix retry loop in client.py"},
                {"role": "assistant", "content": [{"type": "text", "text": "Implemented backoff in client.py."}]},
            ]
        }
        transcript = thread_payload_to_transcript(payload)
        self.assertIn("user: Fix retry loop in client.py", transcript)
        self.assertIn("Implemented backoff in client.py.", transcript)

        with patch("moralmaxxing.cli.list_threads", return_value=threads), patch(
            "moralmaxxing.cli.show_thread", return_value=payload
        ), patch("moralmaxxing.cli.start_handoff_thread", return_value="thr-clean") as mock_start:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(["t3-handoff", "--project", ".", "--start", "--title", "Clean"])
            self.assertEqual(rc, 0)
            self.assertIn("thr-clean", buf.getvalue())
            mock_start.assert_called_once()


if __name__ == "__main__":
    unittest.main()
