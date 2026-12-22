import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from workmaxxing import context

SAMPLE = """## Context Usage
**Tokens:** 59.5k / 400k (15%)
### MCP Tools
| Tool | Server | Tokens |
|------|--------|--------|
| mcp__claude_ai_Google_Drive__copy_file | claude_ai_Google_Drive | 617 |
| mcp__meshy__meshy_rig | meshy | 1.2k |
| mcp__meshy__meshy_uv | meshy | 1.2k |
### Skills
| Skill | Source | Tokens |
|-------|--------|--------|
| animate | User | ~160 |
| drip:ui | Plugin | ~70 |
"""


class ContextTests(unittest.TestCase):
    def test_parse(self) -> None:
        self.assertEqual(
            context.parse_context(SAMPLE),
            {"total": 59500, "servers": ["claude_ai_Google_Drive", "meshy"], "skills": ["animate"]},
        )
        with self.assertRaises(ValueError):
            context.parse_context("no table")

    def test_switch_off_and_on_leaves_other_settings_alone(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / ".claude" / "settings.local.json"
            path.parent.mkdir()
            original = {"theme": "dark", "deniedMcpServers": [{"serverName": "mine"}]}
            path.write_text(json.dumps(original), encoding="utf-8")
            names = ["claude_ai_Google_Drive", "meshy", "drip@x", "skills", "Workflow"]
            with patch.object(context, "_context", return_value=context.parse_context(SAMPLE)), patch.object(
                context, "enabled_plugins", return_value=["drip@x"]
            ):
                context.switch(root, off=names, on=[])
                data = json.loads(path.read_text(encoding="utf-8"))
                self.assertIn({"serverName": "claude.ai Google Drive"}, data["deniedMcpServers"])
                self.assertEqual(data["enabledPlugins"], {"drip@x": False})
                self.assertEqual(data["permissions"], {"deny": ["Workflow"]})
                self.assertEqual(data["skillOverrides"], {"animate": "user-invocable-only"})
                with self.assertRaises(ValueError):
                    context.switch(root, off=["typo"], on=[])
                context.switch(root, off=[], on=names)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), original)


if __name__ == "__main__":
    unittest.main()
