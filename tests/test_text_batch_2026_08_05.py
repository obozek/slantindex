import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TextBatch20260805Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(
            (ROOT / "data/research/text-batches/2026-08-05.json").read_text()
        )
        cls.broadcast = json.loads(
            (ROOT / "data/research/broadcasts/2026-08-05.json").read_text()
        )[0]

    def test_guest_roles_and_repeats_are_not_conflated(self):
        self.assertEqual(
            [credit["name"] for credit in self.broadcast["guestCredits"]],
            ["Jan Hrnčíř", "Jiří Rusnok"],
        )
        self.assertNotIn("Lucie Vopálenská", self.broadcast["guestCredits"])
        self.assertEqual(len(self.broadcast["slots"]), 4)
        self.assertEqual(sum(slot["repeat"] for slot in self.broadcast["slots"]), 3)

    def test_personal_score_and_uncertainty_are_distinct(self):
        assessments = {item["subject"]: item for item in self.batch["assessments"]}
        self.assertEqual(assessments["jan-hrncir"]["score"], 1)
        self.assertIsNone(assessments["jan-hrncir"]["organization"])
        self.assertEqual(assessments["jiri-rusnok"]["status"], "insufficient")
        self.assertIsNone(assessments["jiri-rusnok"]["score"])

    def test_cultural_exclusions_are_sourced(self):
        exclusions = [
            claim for claim in self.batch["reviewedAppearances"]
            if claim["axis"] == "cultural"
        ]
        self.assertEqual(len(exclusions), 2)
        self.assertTrue(all(claim["status"] == "excluded" for claim in exclusions))
        self.assertTrue(all(claim.get("scopeSource") for claim in exclusions))

    def test_existing_guest_is_patched_and_new_portrait_has_rights(self):
        self.assertEqual(self.batch["guestProfilePatches"][0]["id"], "jan-hrncir")
        self.assertEqual(self.batch["guestProfiles"][0]["id"], "jiri-rusnok")
        portrait = self.batch["images"]["jiri-rusnok"]
        self.assertEqual(portrait["license"], "CC BY-SA 3.0")
        self.assertTrue((ROOT / "site/public/profily/jiri-rusnok.jpg").is_file())

    def test_personal_score_supersedes_party_score_in_later_appearance(self):
        reviewed = json.loads(
            (ROOT / "data/research/reviewed-contributions.json").read_text()
        )
        appearance = next(
            item for item in reviewed["appearances"]
            if item.get("person") == "Jan Hrnčíř" and item["axis"] == "economic"
        )
        self.assertEqual(appearance["subject"], "jan-hrncir")
        self.assertEqual(appearance["assessment"], "jan-hrncir-economic-2026-08")
        self.assertEqual(appearance["revision"], 2)


if __name__ == "__main__":
    unittest.main()
