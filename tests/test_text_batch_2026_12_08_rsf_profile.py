import hashlib
import json
from unittest import TestCase

from slantindex.release import ROOT


class RsfProfileAndAssessmentTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads((
            ROOT / "data/research/text-batches/2026-12-08-zz-rsf-profil-posudek.json"
        ).read_text())
        cls.profile_batch = json.loads((
            ROOT / "data/research/text-batches/2026-12-08-zpravy-profily-03.json"
        ).read_text())

    def test_institution_profile_separates_scored_and_insufficient_axes(self):
        institution, = self.batch["institutions"]
        self.assertEqual(institution["id"], "reporteri-bez-hranic")
        self.assertEqual({note["axis"] for note in institution["axisNotes"]},
                         {"economic", "cultural"})
        self.assertIn("+1", institution["finding"])
        self.assertIn("číselné skóre chybí", institution["finding"])

    def test_assessments_have_current_owner_period_and_evidence_hashes(self):
        assessments = {item["axis"]: item for item in self.batch["assessments"]}
        self.assertEqual((assessments["economic"]["status"],
                          assessments["economic"]["score"]), ("insufficient", None))
        self.assertEqual((assessments["cultural"]["status"],
                          assessments["cultural"]["score"]), ("scored", 1))
        for item in assessments.values():
            self.assertEqual(item["subject"], "reporteri-bez-hranic")
            self.assertEqual(item["organization"], "Reportéři bez hranic")
            self.assertEqual(item["since"], "2026-04-08")
            canonical = json.dumps(item["evidence"], ensure_ascii=False,
                                   sort_keys=True, separators=(",", ":"))
            self.assertEqual(item["evidenceHash"],
                             hashlib.sha256(canonical.encode()).hexdigest())

    def test_appearance_uses_institution_scores_and_cultural_revision(self):
        decisions = {item["axis"]: item for item in self.batch["reviewedAppearances"]}
        self.assertEqual(set(decisions), {"economic", "cultural"})
        self.assertTrue(all(item["capacity"] == "institution" for item in decisions.values()))
        self.assertTrue(all(item["organization"] == "Reportéři bez hranic"
                            for item in decisions.values()))
        self.assertEqual(decisions["economic"]["assessment"],
                         "reporteri-bez-hranic-economic-insufficient-2026")
        self.assertEqual((decisions["cultural"]["previousRevision"],
                          decisions["cultural"]["revision"]), (1, 2))
        self.assertEqual(decisions["cultural"]["assessment"],
                         "reporteri-bez-hranic-cultural-2026")

    def test_person_profile_has_role_distinction_and_licensed_portrait(self):
        profile = next(item for item in self.profile_batch["guestProfiles"]
                       if item["id"] == "thibaut-bruttin")
        appearance, = profile["appearances"]
        self.assertIn("host zastupující RSF", appearance["roleNote"])
        self.assertIn("Věra Štechrová", appearance["roleNote"])
        self.assertIn("nikoli repríza", appearance["roleNote"])
        self.assertIn("osobní skóre", appearance["cultural"])
        image = self.batch["images"]["thibaut-bruttin"]
        self.assertEqual((image["credit"], image["license"]),
                         ("Runawaymo", "CC BY-SA 4.0"))
        self.assertTrue((ROOT / "site/public/profily/thibaut-bruttin.webp").is_file())


if __name__ == "__main__":
    import unittest
    unittest.main()
