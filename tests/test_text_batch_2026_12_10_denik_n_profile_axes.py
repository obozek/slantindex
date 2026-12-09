import hashlib
import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/research/text-batches/2026-12-10-denik-n-profile-axes.json"


class DenikNProfileAxesBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(BATCH.read_text())
        cls.profile = cls.batch["institutions"][0]
        cls.assessments = {row["id"]: row for row in cls.batch["assessments"]}

    def test_institution_profile_covers_both_axes_without_inventing_scores(self):
        self.assertEqual(self.profile["id"], "denik-n")
        self.assertEqual({note["axis"] for note in self.profile["axisNotes"]}, {"economic", "cultural"})
        institution = [row for row in self.assessments.values() if row["subject"] == "denik-n"]
        self.assertEqual({row["axis"] for row in institution}, {"economic", "cultural"})
        for assessment in institution:
            self.assertEqual((assessment["status"], assessment["score"]), ("insufficient", None))
            self.assertEqual(assessment["decision"], "approved")
            self.assertTrue(assessment["publishable"])

    def test_person_and_institution_positions_stay_separate(self):
        self.assertIn("nikoli automaticky Petru Koubskému ani Petře Procházkové", self.profile["finding"])
        self.assertIn("nepřenášejí", self.profile["finding"])
        for row in self.assessments.values():
            if row["subject"] == "petra-prochazkova":
                self.assertIsNone(row["organization"])

    def test_petra_gets_completed_personal_reviews_on_both_axes(self):
        personal = [row for row in self.assessments.values() if row["subject"] == "petra-prochazkova"]
        self.assertEqual({row["axis"] for row in personal}, {"economic", "cultural"})
        for assessment in personal:
            self.assertEqual((assessment["status"], assessment["score"]), ("insufficient", None))
            self.assertEqual((assessment["decision"], assessment["publishable"]), ("approved", True))
            self.assertIn("ani 0", assessment["reason"])

    def test_evidence_hashes_are_reproducible(self):
        for assessment in self.assessments.values():
            digest = hashlib.sha256(json.dumps(
                assessment["evidence"], ensure_ascii=False, sort_keys=True,
                separators=(",", ":"),
            ).encode()).hexdigest()
            self.assertEqual(assessment["evidenceHash"], digest)

    def test_two_people_get_current_official_profile_sources(self):
        expected = {"petr-koubsky", "petra-prochazkova"}
        self.assertEqual({row["id"] for row in self.batch["guestProfilePatches"]}, expected)
        self.assertEqual({row["subject"] for row in self.batch["profileSources"]}, expected)
        self.assertTrue(all("denikn.cz/autor/" in row["url"] for row in self.batch["profileSources"]))

    def test_existing_licensed_petra_portrait_is_preserved(self):
        images = json.loads((ROOT / "data/research/profile-images.json").read_text())
        portrait = images["petra-prochazkova"]
        self.assertEqual(portrait["license"], "CC BY 4.0")
        self.assertEqual(portrait["credit"], "Jindřich Nosek (NoJin)")
        self.assertTrue((ROOT / "site/public" / portrait["image"].lstrip("/")).exists())

    def test_unlicensed_logo_is_not_copied(self):
        self.assertNotIn("images", self.batch)
        self.assertIn("neuvádí licenci", self.profile["finding"])
        self.assertEqual(self.profile["logoRules"], "https://denikn.cz/ke-stazeni/")

    def test_batch_does_not_change_relevance_or_exclusions(self):
        self.assertNotIn("reviewedAppearances", self.batch)
        self.assertNotIn("exclusions", self.batch)


if __name__ == "__main__":
    unittest.main()
