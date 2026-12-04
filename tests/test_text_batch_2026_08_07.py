import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TextBatch20260807Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(
            (ROOT / "data/research/text-batches/2026-08-07.json").read_text()
        )
        cls.broadcast = json.loads(
            (ROOT / "data/research/broadcasts/2026-08-07.json").read_text()
        )[0]

    def test_guest_roles_and_repeats_are_not_conflated(self):
        self.assertEqual(
            [profile["name"] for profile in self.batch["guestProfiles"]],
            ["Martina Šochmanová", "Milan Kubek"],
        )
        self.assertNotIn("Lucie Vopálenská", self.broadcast["guestCredits"])
        self.assertEqual(len(self.broadcast["slots"]), 4)
        self.assertEqual(sum(slot["repeat"] for slot in self.broadcast["slots"]), 3)

    def test_both_axes_have_sourced_exclusions(self):
        decisions = self.batch["reviewedAppearances"]
        self.assertEqual(len(decisions), 4)
        self.assertEqual(
            {(item["person"], item["axis"]) for item in decisions},
            {
                ("Martina Šochmanová", "economic"),
                ("Martina Šochmanová", "cultural"),
                ("Milan Kubek", "economic"),
                ("Milan Kubek", "cultural"),
            },
        )
        self.assertTrue(all(item["status"] == "excluded" for item in decisions))
        self.assertTrue(all(item.get("scopeSource") for item in decisions))
        self.assertTrue(all(item["creditMethod"] == "equal-share" for item in decisions))
        self.assertTrue(all(item["participantCount"] == 2 for item in decisions))

    def test_institution_names_and_image_rights_are_explicit(self):
        institutions = {item["id"]: item for item in self.batch["institutions"]}
        self.assertEqual(
            set(institutions), {"ceska-asociace-sester", "ceska-lekarska-komora"}
        )
        self.assertIn("obecnou licenci", institutions["ceska-asociace-sester"]["finding"])
        self.assertIn("licenci", institutions["ceska-lekarska-komora"]["finding"])
        self.assertEqual(self.batch["images"]["milan-kubek"]["license"], "CC BY-SA 4.0")
        self.assertIn(
            "licenci k převzetí",
            self.batch["guestProfiles"][0]["portraitNote"]["text"],
        )


if __name__ == "__main__":
    unittest.main()
