import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TextBatch20260810Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(
            (ROOT / "data/research/text-batches/2026-08-10.json").read_text()
        )
        cls.broadcast = json.loads(
            (ROOT / "data/research/broadcasts/2026-08-10.json").read_text()
        )[0]

    def test_guest_roles_and_repeats_are_not_conflated(self):
        self.assertEqual(
            [profile["name"] for profile in self.batch["guestProfiles"]],
            ["Irena Hůlová", "Hana Konečná"],
        )
        self.assertNotIn("Lucie Vopálenská", self.broadcast["guestCredits"])
        self.assertEqual(len(self.broadcast["slots"]), 3)
        self.assertEqual(sum(slot["repeat"] for slot in self.broadcast["slots"]), 2)

    def test_scores_are_personal_and_economic_axis_is_excluded(self):
        scores = {
            assessment["subject"]: assessment["score"]
            for assessment in self.batch["assessments"]
        }
        self.assertEqual(scores, {"irena-hulova": 1, "hana-konecna": -1})
        self.assertTrue(
            all(assessment["organization"] is None for assessment in self.batch["assessments"])
        )
        economic = [
            claim for claim in self.batch["reviewedAppearances"]
            if claim["axis"] == "economic"
        ]
        self.assertEqual(len(economic), 2)
        self.assertTrue(all(claim["status"] == "excluded" for claim in economic))
        self.assertTrue(all(claim.get("scopeSource") for claim in economic))

    def test_uncertain_commission_affiliation_is_public(self):
        commission = next(
            institution for institution in self.batch["institutions"]
            if institution["id"] == "eticka-komise-mzcr"
        )
        self.assertIn("nepotvrzuje obnovené složení", commission["finding"])
        affiliation = next(
            item for item in self.batch["affiliations"]
            if item["institution"] == "eticka-komise-mzcr"
        )
        self.assertIn("potvrzení", affiliation["role"])


if __name__ == "__main__":
    unittest.main()
