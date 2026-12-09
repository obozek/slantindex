import hashlib
import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/research/text-batches/2026-12-09-evropska-komise-economic-axis.json"


class EuropeanCommissionEconomicAxisBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(BATCH.read_text())
        cls.profile = cls.batch["institutions"][0]
        cls.assessment = cls.batch["assessments"][0]

    def test_profile_publishes_both_axes_and_keeps_score_owner_explicit(self):
        self.assertEqual(self.profile["id"], "evropska-komise")
        notes = {note["axis"]: note for note in self.profile["axisNotes"]}
        self.assertEqual(set(notes), {"economic", "cultural"})
        self.assertIn("ekonomické skóre +1", self.profile["finding"])
        self.assertIn("kulturní skóre +1", self.profile["finding"])
        self.assertIn("patří Komisi", self.profile["finding"])
        self.assertIn("nepřebírá", self.profile["finding"])

    def test_economic_score_is_approved_but_not_overstated(self):
        self.assertEqual(
            (self.assessment["subject"], self.assessment["organization"], self.assessment["axis"]),
            ("evropska-komise", "Evropská komise", "economic"),
        )
        self.assertEqual((self.assessment["status"], self.assessment["score"]), ("scored", 1))
        self.assertEqual(
            (self.assessment["decision"], self.assessment["publishable"]),
            ("approved", True),
        )
        self.assertIn("1,13 % na 1,15 % HND", self.assessment["reason"])
        self.assertIn("vylučují +2", self.assessment["counterevidence"])
        self.assertIn("o 5 %", self.assessment["counterevidence"])

    def test_assessment_evidence_hash_is_reproducible(self):
        digest = hashlib.sha256(json.dumps(
            self.assessment["evidence"], ensure_ascii=False, sort_keys=True,
            separators=(",", ":"),
        ).encode()).hexdigest()
        self.assertEqual(self.assessment["evidenceHash"], digest)

    def test_primary_position_and_independent_control_source_are_distinct(self):
        note = next(row for row in self.profile["axisNotes"] if row["axis"] == "economic")
        self.assertTrue(self.assessment["evidence"]["url"].startswith("https://commission.europa.eu/"))
        self.assertIn("https://www.eca.europa.eu/", note["reason"])
        self.assertIn("návrh Komise", note["reason"])
        self.assertIn("ne o schválený rozpočet", note["reason"])

    def test_jan_dusik_profile_patch_has_official_role_source(self):
        patch = self.batch["guestProfilePatches"][0]
        source = self.batch["profileSources"][0]
        self.assertEqual((patch["id"], source["subject"]), ("jan-dusik", "jan-dusik"))
        self.assertIn("zástupce generálního ředitele", patch["description"])
        self.assertTrue(source["url"].startswith("https://commission.europa.eu/"))

    def test_protected_logo_is_not_copied(self):
        self.assertNotIn("images", self.batch)
        self.assertIn("bez převzatého loga", self.profile["finding"])
        self.assertTrue(self.profile["logoRules"].endswith("/legal-notice_cs"))


if __name__ == "__main__":
    unittest.main()
