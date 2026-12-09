import hashlib
import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/research/text-batches/2026-12-09-cesky-rozhlas-profile-axes.json"


class CeskyRozhlasProfileAxesBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(BATCH.read_text())
        cls.profile = cls.batch["institutions"][0]
        cls.assessments = {row["axis"]: row for row in cls.batch["assessments"]}

    def test_profile_covers_both_axes_without_inventing_scores(self):
        self.assertEqual(self.profile["id"], "cesky-rozhlas")
        self.assertEqual({note["axis"] for note in self.profile["axisNotes"]}, {"economic", "cultural"})
        self.assertEqual(set(self.assessments), {"economic", "cultural"})
        for assessment in self.assessments.values():
            self.assertEqual((assessment["status"], assessment["score"]), ("insufficient", None))
            self.assertEqual(assessment["decision"], "approved")
            self.assertTrue(assessment["publishable"])

    def test_person_and_institution_ownership_boundary_is_explicit(self):
        self.assertIn("patří Českému rozhlasu", self.profile["finding"])
        for name in ("Lukáši Jelínkovi", "Janě Klímové", "Petru Hartmanovi"):
            self.assertIn(name, self.profile["finding"])
        self.assertIn("nepřenáší skóre", self.profile["finding"])

    def test_institutional_neutrality_is_not_misreported_as_zero(self):
        self.assertIn("ani na 0", self.assessments["economic"]["reason"])
        self.assertIn("ani 0", self.assessments["cultural"]["reason"])
        self.assertIn("nereprezentují názor", self.assessments["cultural"]["evidence"]["quote"])

    def test_financing_exception_is_not_overstated_as_fiscal_policy(self):
        note = next(row for row in self.profile["axisNotes"] if row["axis"] == "economic")
        self.assertIn("regulaci vysílání", note["reason"])
        self.assertIn("celkové výše daní", note["reason"])

    def test_evidence_hashes_are_reproducible(self):
        for assessment in self.assessments.values():
            digest = hashlib.sha256(json.dumps(
                assessment["evidence"], ensure_ascii=False, sort_keys=True,
                separators=(",", ":"),
            ).encode()).hexdigest()
            self.assertEqual(assessment["evidenceHash"], digest)

    def test_all_three_recent_people_get_official_profile_sources(self):
        expected = {"lukas-jelinek", "jana-klimova", "petr-hartman"}
        self.assertEqual({row["id"] for row in self.batch["guestProfilePatches"]}, expected)
        self.assertEqual({row["subject"] for row in self.batch["profileSources"]}, expected)
        self.assertTrue(all("rozhlas.cz/" in row["url"] for row in self.batch["profileSources"]))

    def test_unlicensed_logo_and_portraits_are_not_copied(self):
        self.assertNotIn("images", self.batch)
        self.assertIn("finální schválení", self.profile["finding"])
        self.assertIn("portréty", self.profile["finding"])
        self.assertTrue(self.profile["logoRules"].startswith("https://informace.rozhlas.cz/"))

    def test_batch_does_not_change_relevance_or_exclusions(self):
        self.assertNotIn("reviewedAppearances", self.batch)
        self.assertNotIn("exclusions", self.batch)


if __name__ == "__main__":
    unittest.main()
