"""Run scripts/install.sh against a temporary home folder."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "council"


class InstallTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.claude_link = self.home / ".claude" / "skills" / "council"
        self.codex_link = self.home / ".agents" / "skills" / "council"

    def install(self, *arguments):
        return subprocess.run(["bash", str(REPO / "scripts" / "install.sh"), *arguments], capture_output=True, text=True,
                              env=dict(os.environ, HOME=str(self.home)), check=False)

    def test_links_the_skill_for_each_tool_that_is_present(self):
        (self.home / ".claude").mkdir()
        (self.home / ".codex").mkdir()
        run = self.install()
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(Path(os.readlink(self.claude_link)), SKILL)
        self.assertEqual(Path(os.readlink(self.codex_link)), SKILL)
        self.assertTrue((self.claude_link / "SKILL.md").is_file())

    def test_skips_a_tool_that_is_not_installed(self):
        (self.home / ".claude").mkdir()
        run = self.install()
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue(self.claude_link.is_symlink())
        self.assertFalse((self.home / ".agents").exists())

    def test_second_run_changes_nothing(self):
        (self.home / ".claude").mkdir()
        self.install()
        run = self.install()
        self.assertEqual(run.returncode, 0)
        self.assertIn("ok ", run.stdout)

    def test_refuses_to_replace_a_skill_it_did_not_make(self):
        self.claude_link.mkdir(parents=True)
        (self.claude_link / "SKILL.md").write_text("someone else's skill", encoding="utf-8")
        run = self.install()
        self.assertEqual(run.returncode, 1)
        self.assertIn("REFUSED", run.stderr)
        self.assertEqual((self.claude_link / "SKILL.md").read_text(encoding="utf-8"), "someone else's skill")

    def test_uninstall_removes_only_its_own_links(self):
        (self.home / ".claude").mkdir()
        self.codex_link.mkdir(parents=True)
        self.install()
        run = self.install("--uninstall")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertFalse(self.claude_link.exists())
        self.assertTrue(self.codex_link.is_dir())


if __name__ == "__main__":
    unittest.main()
