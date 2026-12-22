from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from moralmaxxing.cli import main
from moralmaxxing.config import DEFAULT_CONFIG, active_prompts, config_path, manifest_path
from moralmaxxing.handoff import find_latest_transcript, summarize_local
from moralmaxxing.setup import _claude_wrapper_content, run_setup, undo_setup, uninstall_setup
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
            self.assertEqual(statuses[("wrapper", "claude")], "created")
            self.assertEqual(statuses[("config", "codex")], "created")
            self.assertEqual(statuses[("config", "opencode")], "created")
            self.assertEqual(statuses[("instructions", "codex")], "updated")

            # Verify lean replace-mode defaults
            self.assertTrue(config_path(home).is_file())
            self.assertTrue(manifest_path(home).is_file())
            style_md = (home / ".claude" / "output-styles" / "moralmaxxing.md").read_text(encoding="utf-8")
            self.assertIn("keep-coding-instructions: false", style_md)
            self.assertIn("Memory:", style_md)
            codex_toml = (home / ".codex" / "moralmaxxing.config.toml").read_text(encoding="utf-8")
            self.assertIn("model_instructions_file =", codex_toml)
            oc_agent = (home / ".config" / "opencode" / "agents" / "moralmaxxing.md").read_text(encoding="utf-8")
            self.assertIn("mode: primary", oc_agent)
            self.assertNotIn("Always check the license", (home / ".codex" / "AGENTS.md").read_text(encoding="utf-8"))

            wrapper_files = list((home / ".moralmaxxing" / "bin").iterdir())
            self.assertEqual(len(wrapper_files), 1)
            wrapper_txt = wrapper_files[0].read_text(encoding="utf-8")
            self.assertIn("--system-prompt-file", wrapper_txt)
            self.assertIn("--exclude-dynamic-system-prompt-sections", wrapper_txt)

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

    def test_undo_restores_vanilla_prompt_and_can_be_turned_on_again(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            home = Path(tmp) / "home"
            root.mkdir()
            (home / ".claude").mkdir(parents=True)
            claude_md = home / ".claude" / "CLAUDE.md"
            settings = home / ".claude" / "settings.json"
            style = home / ".claude" / "output-styles" / "moralmaxxing.md"
            orig_md = "- Always check the license before coding.\n- Keep builds green.\n"
            orig_settings = {"theme": "dark", "outputStyle": "Explanatory"}
            claude_md.write_text(orig_md, encoding="utf-8")
            settings.write_text(json.dumps(orig_settings), encoding="utf-8")
            cfg = config_path(home)
            cfg.parent.mkdir()
            cfg.write_text(json.dumps({"providers": {"claude": {"persist_output_style": True}}}), encoding="utf-8")

            def setup(**kw):
                run_setup(root, tools=("claude", "codex"), scope="user", home=home, dry_run=False, **kw)

            setup()
            setup(prompt_text="Changed prompt.")  # a second write must not spoil the way back
            self.assertEqual(json.loads(settings.read_text(encoding="utf-8"))["outputStyle"], "moralmaxxing")

            before = claude_md.read_text(encoding="utf-8")
            self.assertTrue(undo_setup(root, home=home, dry_run=True))
            self.assertEqual(claude_md.read_text(encoding="utf-8"), before)

            undo_setup(root, tools=("claude",), home=home)
            self.assertNotIn("moralmaxxing", claude_md.read_text(encoding="utf-8"))
            self.assertNotIn("Changed prompt", claude_md.read_text(encoding="utf-8"))
            self.assertEqual(json.loads(settings.read_text(encoding="utf-8")), orig_settings)
            self.assertFalse(style.exists())
            self.assertEqual(list((home / ".moralmaxxing" / "bin").iterdir()), [])
            self.assertTrue(cfg.is_file())
            self.assertTrue((home / ".codex" / "moralmaxxing.config.toml").is_file())  # other tool untouched
            self.assertEqual(undo_setup(root, tools=("claude",), home=home), [])

            setup()
            self.assertTrue(style.is_file())
            uninstall_setup(root, home=home, dry_run=False)
            self.assertNotIn("moralmaxxing", claude_md.read_text(encoding="utf-8"))
            self.assertFalse(style.exists())

    def test_setup_is_the_default_everywhere_and_undo_puts_back_the_exact_settings(self) -> None:
        tools = ("claude", "codex", "opencode")
        codex_plain = 'model = "x"\n\n[mcp_servers.a]\nmodel_instructions_file = "not-top-level"\n'
        for revert in (undo_setup, uninstall_setup):
            for claude, codex, opencode in (
                ({"theme": "dark"}, codex_plain, {"providers": {}}),
                ({"agent": "mine"}, 'model_instructions_file = "mine.md"\n' + codex_plain, {"default_agent": "mine"}),
            ):
                with self.subTest(f"{revert.__name__} {claude}"), tempfile.TemporaryDirectory() as tmp:
                    home = Path(tmp).resolve()
                    files = {
                        home / ".claude" / "settings.json": json.dumps(claude, indent=2) + "\n",
                        home / ".codex" / "config.toml": codex,
                        home / ".config" / "opencode" / "opencode.json": json.dumps(opencode, indent=2) + "\n",
                    }
                    for path, text in files.items():
                        path.parent.mkdir(parents=True)
                        path.write_text(text, encoding="utf-8")

                    self.assertFalse(any(active_prompts(home).values()))
                    for _ in range(2):
                        run_setup(home, tools=tools, home=home, dry_run=False)
                    state = active_prompts(home)
                    self.assertEqual({t: state[t] for t in tools}, dict.fromkeys(tools, True))

                    revert(home, home=home, dry_run=False)
                    self.assertFalse(any(active_prompts(home).values()))
                    for path, text in files.items():
                        self.assertEqual(path.read_text(encoding="utf-8"), text)
                    self.assertFalse((home / ".claude" / "agents" / "moralmaxxing.md").exists())

    def test_rules_load_once_when_the_prompt_is_replaced(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            claude_md = home / ".claude" / "CLAUDE.md"
            claude_md.parent.mkdir()
            claude_md.write_text("- Mine.\n", encoding="utf-8")
            cfg = config_path(home)
            cfg.parent.mkdir()
            cfg.write_text(json.dumps({"providers": {"claude": {"default": False}}}), encoding="utf-8")
            run_setup(home, tools=("claude",), home=home, dry_run=False)
            self.assertIn("moralmaxxing", claude_md.read_text(encoding="utf-8"))

            cfg.write_text("{}", encoding="utf-8")
            run_setup(home, tools=("claude",), home=home, dry_run=False)
            self.assertTrue(active_prompts(home)["claude"])
            self.assertEqual(claude_md.read_text(encoding="utf-8"), "- Mine.\n")

    def test_cold_voice_is_remembered_and_can_be_switched_back(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            prompt = home / ".claude" / "agents" / "moralmaxxing.md"

            def setup(**kw) -> str:
                run_setup(home, tools=("claude",), home=home, dry_run=False, **kw)
                return prompt.read_text(encoding="utf-8")

            normal = setup()
            cold = setup(voice="cold")
            self.assertIn("You are cold", cold)
            self.assertNotIn(DEFAULT_CONFIG["base_principles"][0], cold)
            self.assertIn(DEFAULT_CONFIG["base_principles"][1], cold)
            self.assertEqual(setup(), cold)
            self.assertEqual(setup(voice="normal"), normal)

    def test_undo_keeps_an_agent_the_user_picked_after_setup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            run_setup(home, tools=("claude",), home=home, dry_run=False)
            settings = home / ".claude" / "settings.json"
            settings.write_text(json.dumps({"agent": "mine"}), encoding="utf-8")
            uninstall_setup(home, home=home, dry_run=False)
            self.assertEqual(json.loads(settings.read_text(encoding="utf-8")), {"agent": "mine"})

    def test_untouched_old_rules_are_upgraded_and_custom_ones_kept(self) -> None:
        for rules, expected in (
            (["Verify before claiming done: quote the command/output or read the file first; otherwise say unverified."],
             DEFAULT_CONFIG["base_principles"]),
            (["Mine."], ["Mine."]),
        ):
            with self.subTest(rules[0]), tempfile.TemporaryDirectory() as tmp:
                home = Path(tmp)
                cfg = config_path(home)
                cfg.parent.mkdir()
                cfg.write_text(json.dumps({"base_principles": rules}), encoding="utf-8")
                run_setup(home, tools=("claude",), home=home, dry_run=False)
                self.assertEqual(json.loads(cfg.read_text(encoding="utf-8"))["base_principles"], expected)
                prompt = (home / ".moralmaxxing" / "prompts" / "claude.md").read_text(encoding="utf-8")
                self.assertIn(expected[0], prompt)

    def test_windows_wrapper_is_a_batch_file(self) -> None:
        text = _claude_wrapper_content(Path("prompts") / "claude.md", mode="replace", exclude_dynamic=False, windows=True)
        self.assertTrue(text.startswith("@echo off\n"))
        self.assertIn('claude --system-prompt-file "%~dp0..\\prompts\\claude.md" %*', text)

    def test_undo_restores_trimmed_lines_when_file_is_unedited(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            claude_md = home / ".claude" / "CLAUDE.md"
            claude_md.parent.mkdir()
            orig = "- Always check the license before coding.\n- Keep builds green.\n"
            claude_md.write_text(orig, encoding="utf-8")
            run_setup(home, tools=("claude",), home=home, dry_run=False)
            undo_setup(home, home=home)
            self.assertEqual(claude_md.read_text(encoding="utf-8"), orig)

    def test_undo_and_uninstall_keep_what_the_user_wrote_after_setup(self) -> None:
        for revert in (undo_setup, uninstall_setup):
            with self.subTest(revert.__name__), tempfile.TemporaryDirectory() as tmp:
                home = Path(tmp)
                run_setup(home, tools=("claude",), home=home, dry_run=False)
                claude_md = home / ".claude" / "CLAUDE.md"
                with claude_md.open("a", encoding="utf-8") as fh:
                    fh.write("\n- My own rule.\n")
                revert(home, home=home, dry_run=False)
                self.assertEqual(claude_md.read_text(encoding="utf-8").strip(), "- My own rule.")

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
