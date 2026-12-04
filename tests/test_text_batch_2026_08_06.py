import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TextBatch20260806Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(
            (ROOT / "data/research/text-batches/2026-08-06.json").read_text()
        )
        cls.broadcast = json.loads(
            (ROOT / "data/research/broadcasts/2026-08-06.json").read_text()
        )[0]

    def test_guests_roles_mentions_and_repeats_are_distinct(self):
        self.assertEqual(
            [credit["name"] for credit in self.broadcast["guestCredits"]],
            ["Ivo Strejček", "Petr Fischer"],
        )
        serialized = json.dumps(self.broadcast["guestCredits"], ensure_ascii=False)
        self.assertNotIn("Lucie Vopálenská", serialized)
        self.assertNotIn("Milan Knížák", serialized)
        self.assertEqual(len(self.broadcast["slots"]), 4)
        self.assertEqual(sum(slot["repeat"] for slot in self.broadcast["slots"]), 3)

    def test_both_axes_have_sourced_exclusions(self):
        decisions = self.batch["reviewedAppearances"]
        self.assertEqual(len(decisions), 4)
        self.assertEqual(
            {(item["person"], item["axis"]) for item in decisions},
            {
                ("Ivo Strejček", "economic"),
                ("Ivo Strejček", "cultural"),
                ("Petr Fischer", "economic"),
                ("Petr Fischer", "cultural"),
            },
        )
        self.assertTrue(all(item["status"] == "excluded" for item in decisions))
        self.assertTrue(all(item.get("scopeSource") for item in decisions))
        self.assertTrue(all(item["creditMethod"] == "equal-share" for item in decisions))
        self.assertTrue(all(item["participantCount"] == 2 for item in decisions))

    def test_ownership_and_missing_image_rights_are_explicit(self):
        decisions = self.batch["reviewedAppearances"]
        strejcek = [item for item in decisions if item["person"] == "Ivo Strejček"]
        fischer = [item for item in decisions if item["person"] == "Petr Fischer"]
        self.assertTrue(all(item["capacity"] == "institution" for item in strejcek))
        self.assertTrue(all(item["organization"] == "Institut Václava Klause" for item in strejcek))
        self.assertTrue(all(item["capacity"] == "independent" for item in fischer))
        self.assertTrue(all(item["organization"] is None for item in fischer))
        self.assertIn("licenci", self.batch["guestProfiles"][0]["portraitNote"]["text"])
        institution = self.batch["institutions"][0]
        self.assertIn("licenci", institution["finding"])
        self.assertEqual(self.batch["images"], {})

    def test_existing_fischer_profile_is_patched_not_duplicated(self):
        self.assertEqual(self.batch["guestProfiles"][0]["id"], "ivo-strejcek")
        self.assertEqual(self.batch["guestProfilePatches"][0]["id"], "petr-fischer")


if __name__ == "__main__":
    unittest.main()
