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
| mcp__claude-artifacts__guide | claude-artifacts | 566 |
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
            {"total": 59500, "servers": ["claude_ai_Google_Drive", "meshy", "claude-artifacts"], "skills": ["animate"],
             "tools": {"claude_ai_Google_Drive": ["copy_file"], "meshy": ["meshy_rig", "meshy_uv"], "claude-artifacts": ["guide"]}},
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
            names = ["claude_ai_Google_Drive", "meshy", "drip@x", "skills", "Workflow", "claude-artifacts"]
            with patch.object(context, "_context", return_value=context.parse_context(SAMPLE)), patch.object(
                context, "enabled_plugins", return_value=["drip@x"]
            ):
                context.switch(root, off=names, on=[])
                data = json.loads(path.read_text(encoding="utf-8"))
                self.assertIn({"serverName": "claude.ai Google Drive"}, data["deniedMcpServers"])
                self.assertEqual(data["enabledPlugins"], {"drip@x": False})
                self.assertEqual(data["env"], {"CLAUDE_CODE_DISABLE_ARTIFACT": "1"})
                self.assertEqual(data["permissions"], {"deny": ["Workflow"]})
                self.assertEqual(data["skillOverrides"], {"animate": "user-invocable-only"})
                with self.assertRaises(ValueError):
                    context.switch(root, off=["typo"], on=[])
                context.switch(root, off=[], on=names)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), original)

    def test_everywhere_goes_to_user_settings_and_brings_a_plugin_back(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            path = home / ".claude" / "settings.json"
            path.parent.mkdir()
            original = {"enabledPlugins": {"drip@x": True}}
            path.write_text(json.dumps(original), encoding="utf-8")
            with patch.object(context, "_context", return_value=context.parse_context(SAMPLE)), patch.object(
                Path, "home", return_value=home
            ):
                context.switch(home / "project", off=["drip@x", "meshy"], on=[], everywhere=True)
                self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["enabledPlugins"], {"drip@x": False})
                context.switch(home / "project", off=[], on=["drip@x", "meshy"], everywhere=True)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), original)
            self.assertFalse((home / "project").exists())

    def test_uses_are_counted_and_unused_things_suggested(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / ".claude" / "projects" / "p"
            folder.mkdir(parents=True)

            def call(name: str, day: str, **given: str) -> str:
                block = {"type": "tool_use", "id": "t1", "name": name, "input": given}
                return json.dumps({"message": {"content": [block]}, "timestamp": f"{day}T10:00:00Z"}, separators=(",", ":"))

            lines = [call("mcp__meshy__rig", "2026-12-01"), call("mcp__meshy__rig", "2026-12-03"), call("Artifact", "2026-12-02"),
                     call("mcp__plugin_drip_drip__ui", "2026-12-04"), call("Skill", "2026-12-05", skill="drip:ui")]
            lines.append(call("mcp__1a59c906-04da-521d-bda7-7f71b9f9e01c__copy_file", "2026-12-06"))
            (folder / "a.jsonl").write_text("\n".join(lines), encoding="utf-8")
            uses = context.count_uses(Path(tmp))
            tools = context.parse_context(SAMPLE)["tools"]
            self.assertEqual(context.uses_of("claude_ai_Google_Drive", "mcp", uses, tools), (1, "2026-12-06"))
            self.assertEqual(uses, {
                "tool:copy_file": (1, "2026-12-06"),
                "meshy": (2, "2026-12-03"), "claude-artifacts": (1, "2026-12-02"), "plugin:drip": (2, "2026-12-05"),
            })
        text = context.format_costs((9000, [
            context.Cost("Linear", "mcp", 6500), context.Cost("meshy", "mcp", 900, 2, "2026-12-03"),
            context.Cost("tiny", "mcp", 100), context.Cost("skills", "skills", 1500),
        ]))
        self.assertIn("--everywhere --off Linear\n", text)
        self.assertIn("used 2x, last 2026-12-03", text)

    def test_lazy_changes_only_the_named_server(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".claude.json"
            path.write_text(json.dumps({"x": "é", "mcpServers": {"a": {"command": "a"}, "b": {"command": "b"}}}), encoding="utf-8")
            context.make_lazy(["a"], Path(tmp))
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")),
                             {"x": "é", "mcpServers": {"a": {"command": "a", "alwaysLoad": False}, "b": {"command": "b"}}})
            with self.assertRaises(ValueError):
                context.make_lazy(["nope"], Path(tmp))


if __name__ == "__main__":
    unittest.main()
