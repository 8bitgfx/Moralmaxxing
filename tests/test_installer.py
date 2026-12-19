from pathlib import Path
import tempfile
import unittest

from signal_handoff.installer import build_install_plan, execute_install_plan


class InstallerTests(unittest.TestCase):
    def test_repo_install_dry_run_and_write(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plans = build_install_plan(root, tools=("claude", "codex", "opencode", "agy"), scope="repo")
            self.assertEqual(len(plans), 5)

            dry_results = execute_install_plan(plans, dry_run=True)
            self.assertTrue(all(status == "would-create" for _, status in dry_results))
            self.assertTrue(all(not plan.destination.exists() for plan in plans))

            write_results = execute_install_plan(plans, dry_run=False)
            self.assertTrue(all(status == "created" for _, status in write_results))
            self.assertTrue(all(plan.destination.exists() for plan in plans))

            rerun_results = execute_install_plan(plans, dry_run=False)
            self.assertTrue(all(status == "unchanged" for _, status in rerun_results))


if __name__ == "__main__":
    unittest.main()
