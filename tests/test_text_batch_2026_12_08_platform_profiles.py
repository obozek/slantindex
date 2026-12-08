import json
from pathlib import Path
import unittest


ROOT = Path(__file__).parents[1]


class PlatformProfiles20261208Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads((ROOT / "data/research/text-batches/2026-12-08-platformova-prace-gopala-kzps.json").read_text())

    def test_batch_separates_personal_and_institutional_assessments(self):
        assessments = {row["id"]: row for row in self.batch["assessments"]}
        self.assertEqual(len(assessments), 10)
        self.assertEqual(assessments["marketa-svarcova-cultural-2025"]["score"], 1)
        self.assertEqual(assessments["marketa-svarcova-cultural-2025"]["organization"], None)
        self.assertEqual(assessments["kzps-economic-insufficient-2026"]["score"], -1)
        self.assertEqual(assessments["kzps-economic-insufficient-2026"]["revision"], 2)
        for id_ in ("sociologicky-ustav-av-cr-cultural-2025", "gopala-cultural-2026",
                    "jana-boudnikova-durisova-economic-2026"):
            self.assertEqual((assessments[id_]["status"], assessments[id_]["score"]),
                             ("insufficient", None))

    def test_revisions_publish_one_score_and_two_sourced_exclusions(self):
        rows = {(row["person"], row["axis"]): row for row in self.batch["reviewedAppearances"]}
        self.assertEqual(rows[("Markéta Švarcová", "cultural")]["assessment"],
                         "marketa-svarcova-cultural-2025")
        self.assertEqual(rows[("Jana Boudníková Ďurišová", "economic")]["status"], "relevant")
        for axis in ("economic", "cultural"):
            row = rows[("Jiří Horecký", axis)]
            self.assertEqual((row["subject"], row["capacity"], row["status"]),
                             ("kzps", "institution", "excluded"))
            self.assertIn("Tiskova_zprava_Trh_prace_a_odmenovani_2027.pdf", row["scopeSource"])

    def test_profile_patches_explain_limits_instead_of_inventing_scores(self):
        patches = {row["id"]: row["description"] for row in self.batch["guestProfilePatches"]}
        self.assertIn("nepřipisujeme", patches["jana-boudnikova-durisova"])
        self.assertIn("nepřenáší", patches["jiri-horecky"])
        self.assertIn("vedoucí projektu", patches["marketa-svarcova"])


if __name__ == "__main__":
    unittest.main()
