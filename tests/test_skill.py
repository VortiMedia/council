"""Check that SKILL.md loads as a skill, names only scripts that exist, and that the example seats file loads."""
import re
import sys
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "skills" / "council"
sys.path.insert(0, str(SKILL / "scripts"))

import seats  # noqa: E402

MAX_BODY_LINES = 120  # a skill is standing context once it loads


class SkillFileTest(unittest.TestCase):
    def setUp(self):
        self.text = (SKILL / "SKILL.md").read_text(encoding="utf-8")

    def test_frontmatter_names_the_skill_and_says_when_to_use_it(self):
        head = self.text.split("---\n")[1]
        self.assertIn("name: council\n", head)
        self.assertRegex(head, r"description: .+ Use when .+")

    def test_every_script_the_skill_names_exists(self):
        named = set(re.findall(r"scripts/(\w+\.py)", self.text))
        self.assertEqual(named, {"council.py"})
        for script in named:
            self.assertTrue((SKILL / "scripts" / script).is_file(), script)

    def test_body_stays_short(self):
        self.assertLessEqual(len(self.text.splitlines()), MAX_BODY_LINES)

    def test_the_example_seats_file_loads(self):
        example = seats.load(SKILL / "seats.example.json")
        self.assertEqual(list(example), ["claude", "codex", "gemini", "grok"])


if __name__ == "__main__":
    unittest.main()
