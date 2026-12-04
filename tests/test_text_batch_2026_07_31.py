import hashlib
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TextBatch20260731Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(
            (ROOT / "data/research/text-batches/2026-07-31.json").read_text()
        )
        cls.broadcast = json.loads(
            (ROOT / "data/research/broadcasts/2026-07-31.json").read_text()
        )[0]

    def test_repeat_day_points_to_june_premiere(self):
        self.assertEqual(self.broadcast["date"], "2026-06-18")
        self.assertEqual(len(self.broadcast["slots"]), 8)
        self.assertEqual(sum(slot["repeat"] for slot in self.broadcast["slots"]), 7)
        self.assertEqual(
            sum(slot["start"].startswith("2026-07-31") for slot in self.broadcast["slots"]),
            3,
        )

    def test_guests_presenter_authors_and_mentions_are_distinct(self):
        self.assertEqual(
            [credit["name"] for credit in self.broadcast["guestCredits"]],
            ["Tomáš Kašparovský", "Šimon Stiburek"],
        )
        guest_names = [credit["name"] for credit in self.broadcast["guestCredits"]]
        for non_guest in ("Lukáš Matoška", "kac", "Ministerstvo školství"):
            self.assertNotIn(non_guest, guest_names)

    def test_profiles_and_image_rights_are_explicit(self):
        self.assertEqual(
            {profile["id"] for profile in self.batch["guestProfiles"]},
            {"tomas-kasparovsky", "simon-stiburek"},
        )
        self.assertEqual(self.batch["guestProfilePatches"], [])
        for profile in self.batch["guestProfiles"]:
            self.assertIn("licenc", profile["portraitNote"]["text"].lower())
            self.assertTrue(profile["portraitNote"]["url"].startswith("https://"))

    def test_cultural_scores_are_institutional_zeros(self):
        assessments = {item["id"]: item for item in self.batch["assessments"]}
        self.assertEqual(len(assessments), 2)
        self.assertEqual(
            assessments["rada-vysokych-skol-cultural-2026-05"]["score"], 0
        )
        self.assertEqual(
            assessments[
                "institut-pro-rozvoj-vysokeho-skolstvi-cultural-2026-06"
            ]["score"],
            0,
        )
        self.assertTrue(all(item["status"] == "scored" for item in assessments.values()))
        for item in assessments.values():
            canonical = json.dumps(
                item["evidence"],
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            )
            self.assertEqual(
                item["evidenceHash"],
                hashlib.sha256(canonical.encode()).hexdigest(),
            )

    def test_economic_exclusions_are_sourced_and_public(self):
        economic = [
            item
            for item in self.batch["reviewedAppearances"]
            if item["axis"] == "economic"
        ]
        self.assertEqual(len(economic), 2)
        self.assertTrue(all(item["status"] == "excluded" for item in economic))
        self.assertTrue(all(item["assessment"] is None for item in economic))
        self.assertTrue(all(item["scopeSource"].startswith("https://") for item in economic))
        self.assertTrue(all(item["creditMethod"] == "equal-share" for item in economic))
        self.assertTrue(all(item["participantCount"] == 2 for item in economic))

    def test_institutions_affiliations_and_logo_rights_are_explicit(self):
        self.assertEqual(
            {item["id"] for item in self.batch["institutions"]},
            {"rada-vysokych-skol", "institut-pro-rozvoj-vysokeho-skolstvi"},
        )
        self.assertTrue(
            all("logo" in item["finding"].lower() for item in self.batch["institutions"])
        )
        self.assertEqual(len(self.batch["affiliations"]), 2)


if __name__ == "__main__":
    unittest.main()
