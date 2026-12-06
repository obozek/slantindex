import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TextBatch20261204ProgramCoverageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.days = {
            day: json.loads(
                (ROOT / f"data/research/broadcasts/{day}.json").read_text()
            )
            for day in ("2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04")
        }
        cls.credits = json.loads(
            (ROOT / "data/research/text-batches/2026-12-04-program-coverage.json").read_text()
        )["credits"]

    def test_four_science_editions_cover_seven_schedule_terms(self):
        editions = [
            item
            for day in self.days.values()
            for item in day
            if item["show"] == "Věda Plus"
        ]
        self.assertEqual(len(editions), 4)
        slots = [slot for item in editions for slot in item["slots"]]
        self.assertEqual({slot["id"] for slot in slots}, {
            21440660, 21440773, 21440804, 21440885, 21440916,
            21440998, 21441029,
        })
        self.assertEqual(sum(slot["repeat"] for slot in slots), 3)

    def test_portrait_repeat_keeps_author_and_contributor_out_of_guests(self):
        portrait = next(
            item for item in self.days["2026-12-03"]
            if item["show"] == "Portréty"
        )
        self.assertEqual(portrait["date"], "2024-10-31")
        self.assertEqual(
            [slot["id"] for slot in portrait["slots"]],
            [21440918, 21440944, 21441188],
        )
        self.assertNotIn("guestCredits", portrait)
        roles = self.credits[portrait["creditSource"]]
        self.assertEqual(roles["preparedBy"], "Petr Blažek")
        self.assertEqual(roles["byline"], ["David Hertl"])

    def test_science_moderators_are_not_guests(self):
        editions = [
            item
            for day in self.days.values()
            for item in day
            if item["show"] == "Věda Plus"
        ]
        self.assertTrue(all("guestCredits" not in item for item in editions))
        self.assertEqual(
            {self.credits[item["creditSource"]]["presenter"] for item in editions},
            {"Lucie Vopálenská", "Renata Kropáčková"},
        )


if __name__ == "__main__":
    unittest.main()
