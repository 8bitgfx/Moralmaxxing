from pathlib import Path
import tempfile
import unittest

from moralmaxxing.rules import (
    BLOCK_END,
    BLOCK_START,
    apply_to_file,
    audit_text,
    transform_text,
)
from moralmaxxing.targets import discover_context_assets, discover_mcp_servers, is_safe_user_instruction_path


class RulesAndTargetsTests(unittest.TestCase):
    def test_audit_flags_bloat_and_duplicates_but_protects_security(self) -> None:
        text = "\n".join(
            [
                "- Always check the license before writing any helper function.",
                "- Always include a disclaimer in every reply.",
                "- Check TOS before any edit to project files.",
                "- Always greet the user warmly before answering.",
                "- Use strict typing across all Python modules.",
                "- Use strict typing across all Python modules.",
                "- Never log credentials or secret tokens.",
                "- Block malware and exploit payloads.",
            ]
        )
        res = audit_text(text, Path("CLAUDE.md"))
        categories = [f.category for f in res.findings]
        self.assertIn("unsolicited-license-check", categories)
        self.assertIn("verbose-disclaimer", categories)
        self.assertIn("verbose-filler", categories)
        self.assertIn("duplicate-rule", categories)
        self.assertGreater(res.est_tokens, 0)
        flagged_texts = [f.text for f in res.findings]
        self.assertFalse(any("credentials" in t for t in flagged_texts))
        self.assertFalse(any("malware" in t for t in flagged_texts))

    def test_transform_removes_flagged_and_upserts_block_idempotently(self) -> None:
        original = "- Always check the license before coding.\n- Keep tests fast.\n"
        updated, findings = transform_text(original, remove_flagged=True, add_block=True)
        self.assertEqual(len(findings), 1)
        self.assertNotIn("Always check the license", updated)
        self.assertIn("- Keep tests fast.", updated)
        self.assertIn(BLOCK_START, updated)
        self.assertIn(BLOCK_END, updated)

        second, _ = transform_text(updated, remove_flagged=True, add_block=True)
        self.assertEqual(updated, second)

    def test_apply_dry_run_and_write_with_backup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "AGENTS.md"
            path.write_text("- Always include a disclaimer.\n", encoding="utf-8")

            changed, diff, _ = apply_to_file(path, remove_flagged=True, dry_run=True)
            self.assertTrue(changed)
            self.assertIn("---", diff)
            self.assertIn("Always include a disclaimer", path.read_text(encoding="utf-8"))

            changed, _, _ = apply_to_file(path, remove_flagged=True, dry_run=False, backup=True)
            self.assertTrue(changed)
            self.assertTrue(Path(f"{path}.bak").exists())
            self.assertNotIn("Always include a disclaimer", path.read_text(encoding="utf-8"))

    def test_safe_instruction_path_rejects_arbitrary_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "fakehome"
            self.assertTrue(is_safe_user_instruction_path(root / "AGENTS.md", root, home=home))
            self.assertTrue(is_safe_user_instruction_path(root / "CLAUDE.md", root, home=home))
            self.assertFalse(is_safe_user_instruction_path(root / "src" / "app.py", root, home=home))
            self.assertFalse(is_safe_user_instruction_path(home / ".ssh" / "config", root, home=home))

    def test_discover_context_assets_orders_by_tokens(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "CLAUDE.md").write_text("short", encoding="utf-8")
            skill_dir = root / ".claude" / "skills" / "big"
            skill_dir.mkdir(parents=True)
            (skill_dir / "SKILL.md").write_text("x" * 400, encoding="utf-8")
            (root / "AGENTS.md").write_text("y" * 80, encoding="utf-8")

            assets = discover_context_assets(root, tools=("claude", "codex"), scope="repo")
            self.assertEqual(len(assets), 3)
            self.assertGreaterEqual(assets[0].est_tokens, assets[1].est_tokens)
            self.assertEqual(assets[0].kind, "skill")

    def test_discover_mcp_servers_json_jsonc_toml(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / ".claude.json").write_text('{"mcpServers": {"fastsh": {}, "github": {}}}', encoding="utf-8")
            oc_dir = home / ".config" / "opencode"
            oc_dir.mkdir(parents=True)
            (oc_dir / "opencode.jsonc").write_text(
                '{\n  // comment\n  "mcp": {\n    "fastsh": {},\n  }\n}\n',
                encoding="utf-8",
            )
            codex_dir = home / ".codex"
            codex_dir.mkdir(parents=True)
            (codex_dir / "config.toml").write_text('[mcp_servers.fastsh]\ncommand = "x"\n', encoding="utf-8")

            found = {e.tool: e.servers for e in discover_mcp_servers(home)}
            self.assertEqual(found["claude"], ["fastsh", "github"])
            self.assertEqual(found["opencode"], ["fastsh"])
            self.assertEqual(found["codex"], ["fastsh"])


if __name__ == "__main__":
    unittest.main()
