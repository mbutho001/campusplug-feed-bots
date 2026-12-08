"""marketingskills AI-tell check. Run: python3 -m unittest discover -s tests -v"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from engine import community, copy_lint  # noqa: E402


class CopyLint(unittest.TestCase):
    def test_bans(self):
        for t in ("It's not an app, it's a movement.", "No fees, no forms, no waiting.", "The result? Better marks.",
                  "Best plan ever. Thoughts?", "This is a game-changer for res life", "Ready?! Let's go!!"):
            self.assertTrue(copy_lint.check(t)[1], t)

    def test_clean_and_dash_fix(self):
        t, bad = copy_lint.check("Load-shedding at 6 — again. Who else cooks by candlelight? Drop it below 👇")
        self.assertEqual(bad, [])
        self.assertNotIn("—", t)
        self.assertEqual(copy_lint.check("Exams run 2024-25, 9-5 every day.")[0], "Exams run 2024-25, 9-5 every day.")

    def test_community_drops_tells(self):
        good = {"format": "hot_take", "headline": "Group work should be optional",
                "body": "Group assignments teach teamwork, sure, but one person always carries the whole thing. "
                        "Should lecturers let you choose? Tell us your worst group-work story below."}
        bad = dict(good, body="It's not group work, it's unpaid babysitting. No credit, no thanks, no sleep. "
                              "Who has carried a group before? Tell us below.")
        self.assertTrue(community._valid(dict(good)))
        self.assertFalse(community._valid(bad))


if __name__ == "__main__":
    unittest.main()
