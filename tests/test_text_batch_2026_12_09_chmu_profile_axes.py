import hashlib
import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/research/text-batches/2026-12-09-chmu-profile-axes.json"
APPEARANCE_BATCH = ROOT / "data/research/text-batches/2026-12-08-profily-hlavni-zpravy-26-11.json"


class ChmuProfileAxesBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(BATCH.read_text())
        cls.profile = cls.batch["institutions"][0]
        cls.assessments = {row["axis"]: row for row in cls.batch["assessments"]}
        appearance_batch = json.loads(APPEARANCE_BATCH.read_text())
        cls.appearances = [
            row for row in appearance_batch["reviewedAppearances"]
            if row["subject"] == "petra-sykorova"
        ]

    def test_profile_explains_ownership_and_both_axis_outcomes(self):
        self.assertEqual(self.profile["id"], "cesky-hydrometeorologicky-ustav")
        self.assertIn("nikoli automaticky", self.profile["finding"])
        self.assertIn("Nedostatek podkladů", self.profile["finding"])
        notes = {note["axis"]: note for note in self.profile["axisNotes"]}
        self.assertEqual(set(notes), {"economic", "cultural"})
        self.assertIn("nelze poctivě odvodit", notes["economic"]["reason"])
        self.assertIn("není osobním skóre pracovníka", notes["cultural"]["reason"])

    def test_assessments_have_owner_period_outcome_and_valid_hash(self):
        economic = self.assessments["economic"]
        cultural = self.assessments["cultural"]
        self.assertEqual((economic["status"], economic["score"]), ("insufficient", None))
        self.assertEqual((cultural["status"], cultural["score"]), ("scored", 1))
        self.assertEqual(economic["since"], "2025-01-01")
        self.assertEqual(cultural["since"], "2026-01-01")
        for assessment in self.assessments.values():
            self.assertEqual(assessment["subject"], "cesky-hydrometeorologicky-ustav")
            self.assertEqual(assessment["organization"], "Český hydrometeorologický ústav")
            self.assertEqual((assessment["decision"], assessment["publishable"]),
                             ("approved", True))
            canonical = json.dumps(
                assessment["evidence"], ensure_ascii=False, sort_keys=True,
                separators=(",", ":"),
            )
            digest = hashlib.sha256(canonical.encode()).hexdigest()
            self.assertEqual(assessment["evidenceHash"], digest)

    def test_weather_appearance_stays_personal_expert_and_excluded_per_axis(self):
        decisions = {row["axis"]: row for row in self.appearances}
        self.assertEqual(set(decisions), {"economic", "cultural"})
        for decision in decisions.values():
            self.assertEqual((decision["capacity"], decision["organization"]),
                             ("expert", None))
            self.assertEqual((decision["status"], decision["assessment"]),
                             ("excluded", None))
            self.assertTrue(decision["source"].startswith("https://radiozurnal.rozhlas.cz/"))
            self.assertTrue(decision["reason"])

    def test_profile_has_local_rights_documented_logo(self):
        image = self.batch["images"]["cesky-hydrometeorologicky-ustav"]
        self.assertEqual(image["license"], "Public domain")
        self.assertIn("Wikimedia Commons", image["credit"])
        self.assertTrue(image["source"].startswith("https://commons.wikimedia.org/"))
        self.assertTrue((ROOT / "site/public" / image["image"].lstrip("/")).is_file())


if __name__ == "__main__":
    unittest.main()
