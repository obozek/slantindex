import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TextBatch20261201Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(
            (ROOT / "data/research/text-batches/2026-12-01.json").read_text()
        )
        cls.broadcasts = json.loads(
            (ROOT / "data/research/broadcasts/2026-12-01.json").read_text()
        )
        cls.profiled_broadcasts = [
            item for item in cls.broadcasts
            if item["show"] in {"Pro a proti", "Interview Plus", "Osobnost Plus"}
        ]
        cls.profiles = {
            profile["id"]: profile
            for profile in json.loads(
                (ROOT / "data/research/public-guest-profiles.json").read_text()
            )
        }

    def test_three_editions_cover_nine_schedule_terms(self):
        self.assertEqual(len(self.profiled_broadcasts), 3)
        slots = [
            slot for item in self.profiled_broadcasts for slot in item["slots"]
        ]
        self.assertEqual(len(slots), 9)
        self.assertEqual(sum(slot["repeat"] for slot in slots), 6)
        self.assertEqual(len({slot["id"] for slot in slots}), 9)

    def test_guests_are_distinct_from_presenters_and_authors(self):
        guests = {
            credit["name"]
            for item in self.profiled_broadcasts
            for credit in item.get("guestCredits", [])
        }
        self.assertEqual(
            guests,
            {"Jan Lipavský", "Pavel Růžička", "Stefan Rahmstorf", "Jaroslav Kmenta"},
        )
        editorial = {
            name
            for item in self.batch["credits"].values()
            for name in [item["presenter"], *item["byline"]]
        }
        self.assertTrue(guests.isdisjoint(editorial))

    def test_three_profiles_are_new_and_lipavsky_is_patched(self):
        self.assertEqual(
            {profile["id"] for profile in self.batch["guestProfiles"]},
            {"pavel-ruzicka", "stefan-rahmstorf", "jaroslav-kmenta"},
        )
        self.assertEqual(
            [patch["id"] for patch in self.batch["guestProfilePatches"]],
            ["jan-lipavsky"],
        )

    def test_relevance_keeps_insufficient_evidence_out_of_scores(self):
        reviews = self.batch["reviewedAppearances"]
        self.assertEqual(len(reviews), 8)
        self.assertEqual(sum(item["status"] == "relevant" for item in reviews), 3)
        self.assertEqual(sum(item["status"] == "excluded" for item in reviews), 5)
        rahmstorf = next(
            item
            for item in self.batch["assessments"]
            if item["subject"] == "stefan-rahmstorf"
        )
        self.assertEqual(rahmstorf["status"], "insufficient")
        self.assertIsNone(rahmstorf["score"])

    def test_faculty_links_do_not_collapse_to_parent_university(self):
        self.assertEqual(
            self.profiles["radim-perlin"]["appearances"][0]["institution"],
            "prirodovedecka-fakulta-uk",
        )
        self.assertEqual(
            self.profiles["pavel-vana"]["appearances"][0]["institution"],
            "matematicko-fyzikalni-fakulta-uk",
        )
        institutions = {item["id"] for item in self.batch["institutions"]}
        self.assertTrue(
            {
                "prirodovedecka-fakulta-uk",
                "matematicko-fyzikalni-fakulta-uk",
                "pik-potsdam",
            }.issubset(institutions)
        )


if __name__ == "__main__":
    unittest.main()
