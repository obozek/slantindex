import hashlib
import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/research/text-batches/2026-12-09-hospodarske-noviny-profile-axes.json"


class HospodarskeNovinyProfileAxesBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(BATCH.read_text())
        cls.profile = cls.batch["institutions"][0]
        cls.assessments = {row["axis"]: row for row in cls.batch["assessments"]}

    def test_profile_covers_both_axes_without_inventing_scores(self):
        self.assertEqual(self.profile["id"], "hospodarske-noviny")
        notes = {note["axis"]: note for note in self.profile["axisNotes"]}
        self.assertEqual(set(notes), {"economic", "cultural"})
        self.assertEqual(set(self.assessments), {"economic", "cultural"})
        for assessment in self.assessments.values():
            self.assertEqual((assessment["status"], assessment["score"]), ("insufficient", None))
            self.assertEqual(assessment["decision"], "approved")
            self.assertTrue(assessment["publishable"])

    def test_score_owner_and_person_institution_boundary_are_explicit(self):
        self.assertIn("patří Hospodářským novinám", self.profile["finding"])
        for name in ("Martinu Ehlovi", "Michaele Ryšavé", "Ondřeji Houskovi"):
            self.assertIn(name, self.profile["finding"])
        self.assertIn("neuvádějí jako zástupce kolektivního stanoviska", self.profile["finding"])

    def test_market_values_are_not_confused_with_fiscal_policy(self):
        assessment = self.assessments["economic"]
        self.assertIn("celkové výše daní", assessment["reason"])
        self.assertIn("obecná podpora trhu", assessment["counterevidence"])

    def test_editorial_rights_values_are_not_overstated_as_policy_score(self):
        assessment = self.assessments["cultural"]
        self.assertIn("konkrétní kolektivní návrh", assessment["reason"])
        self.assertIn("neumožňuje převést na +1 nebo +2", assessment["counterevidence"])

    def test_evidence_hashes_are_reproducible(self):
        for assessment in self.assessments.values():
            digest = hashlib.sha256(json.dumps(
                assessment["evidence"], ensure_ascii=False, sort_keys=True,
                separators=(",", ":"),
            ).encode()).hexdigest()
            self.assertEqual(assessment["evidenceHash"], digest)

    def test_all_three_recent_guests_get_official_profile_sources(self):
        patches = {row["id"] for row in self.batch["guestProfilePatches"]}
        sources = {row["subject"] for row in self.batch["profileSources"]}
        expected = {"martin-ehl", "michaela-rysava", "ondrej-houska"}
        self.assertEqual(patches, expected)
        self.assertEqual(sources, expected)
        self.assertTrue(all(row["url"].startswith("https://hn.cz/autori/") for row in self.batch["profileSources"]))

    def test_existing_logo_rights_are_preserved_and_portraits_not_copied(self):
        self.assertNotIn("images", self.batch)
        self.assertIn("Public domain", self.profile["finding"])
        self.assertIn("Portréty", self.profile["finding"])
        self.assertTrue(self.profile["logoRules"].endswith("/loga-produktu-ke-stazeni/"))

    def test_batch_does_not_change_appearance_relevance_or_exclusions(self):
        self.assertNotIn("reviewedAppearances", self.batch)
        self.assertNotIn("exclusions", self.batch)


if __name__ == "__main__":
    unittest.main()
