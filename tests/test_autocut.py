import json
import os
import shutil
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from workmaxxing import autocut, context
from workmaxxing.setup import run_setup, undo_setup
from test_context import SAMPLE

SAMPLE = SAMPLE.replace("### Skills", "| mcp__claude_ai_Linear__CreateIssue | claude_ai_Linear | 4k |\n### Skills")


class AutocutTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.settings = self.home / ".claude" / "settings.json"
        self.user_config = self.home / ".claude.json"
        self.settings.parent.mkdir()
        self.settings.write_text(json.dumps({"theme": "dark", "permissions": {"deny": ["Workflow"]}}), encoding="utf-8")
        self.user_config.write_text(
            json.dumps({"mcpServers": {"meshy": {"command": "m"}, "hot": {"command": "h", "alwaysLoad": True}}}), encoding="utf-8"
        )
        self.before = self.read()
        fake = patch.object(autocut, "_context", return_value=context.parse_context(SAMPLE))
        self.asked = fake.start()
        self.addCleanup(fake.stop)

    def read(self) -> tuple[dict, dict]:
        return tuple(json.loads(p.read_text(encoding="utf-8")) for p in (self.settings, self.user_config))

    def history(self, days: int) -> None:
        folder = self.home / ".claude" / "projects" / "p"
        folder.mkdir(parents=True)
        used = '{"type":"tool_use","id":"t","name":"mcp__claude_ai_Google_Drive__copy_file","input":{}},"timestamp":"2026-12-01"'
        for i in range(autocut.MIN_TRANSCRIPTS):
            (folder / f"{i}.jsonl").write_text(used, encoding="utf-8")
        old = time.time() - days * 86400
        os.utime(folder / "0.jsonl", (old, old))
        long = context.transcripts(self.home) / ("x" * 120) / ("y" * 140 + ".jsonl")  # past the 260 of Windows
        long.parent.mkdir()
        long.write_text(used, encoding="utf-8")
        self.addCleanup(shutil.rmtree, long.parent)

    def test_on_cuts_only_what_was_never_used_and_off_restores_everything(self) -> None:
        self.history(20)
        run_setup(self.home, tools=("claude",), home=self.home, dry_run=False)
        text = autocut.cut(self.home)
        settings, user = self.read()
        self.assertEqual(settings["deniedMcpServers"], [{"serverName": "claude.ai Linear"}])
        self.assertEqual(settings["env"]["CLAUDE_CODE_DISABLE_ARTIFACT"], "1")
        skill = self.home / ".claude" / "skills" / "artifacts"
        self.assertTrue((skill / "SKILL.md").is_file())
        self.assertEqual(settings["permissions"]["deny"], ["Workflow", "ScheduleWakeup", "ReportFindings"])
        self.assertEqual(user["mcpServers"], {"meshy": {"command": "m", "alwaysLoad": False}, "hot": {"command": "h", "alwaysLoad": True}})
        self.assertIn("claude_ai_Linear", text)
        self.assertNotIn("Google_Drive", text)
        undo_setup(self.home, home=self.home)
        self.assertEqual(self.read(), self.before)
        self.assertFalse(skill.exists())

    def test_what_the_user_brought_back_stays(self) -> None:
        self.history(20)
        autocut.cut(self.home)
        context.switch(self.home, off=[], on=["claude_ai_Linear"], everywhere=True, home=self.home)
        autocut.remember(self.home, off=[], on=["claude_ai_Linear"])
        autocut.cut(self.home)
        self.assertNotIn("deniedMcpServers", self.read()[0])

    def test_short_history_proves_nothing(self) -> None:
        self.history(3)
        self.assertIn("nothing counts as unused yet", autocut.cut(self.home))
        self.assertEqual(self.read()[0], {**self.before[0], "env": {"CLAUDE_CODE_DISABLE_ARTIFACT": "1"}})
        self.asked.assert_not_called()


if __name__ == "__main__":
    unittest.main()
