import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/research/text-batches/2026-12-09-ods-profile-axes.json"
REVIEWS = ROOT / "data/research/reviewed-contributions.json"
IMAGES = ROOT / "data/research/profile-images.json"


class OdsProfileAxesBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(BATCH.read_text())
        cls.profile = cls.batch["institutions"][0]
        reviews = json.loads(REVIEWS.read_text())
        cls.assessments = {row["id"]: row for row in reviews["assessments"]}
        cls.image = json.loads(IMAGES.read_text())["ods"]

    def test_profile_is_complete_and_keeps_source_scope_explicit(self):
        self.assertEqual(self.profile["id"], "ods")
        self.assertEqual(self.profile["name"], "ODS")
        self.assertTrue(self.profile["description"])
        self.assertTrue(self.profile["about"].startswith("https://www.ods.cz/"))
        self.assertTrue(self.profile["publication"].startswith("https://www.ods.cz/"))
        self.assertIn("nikoli automaticky jejím jednotlivým členům", self.profile["finding"])

    def test_axis_notes_match_publishable_approved_assessments(self):
        expected = {
            "economic": ("ods-economic-2026", -1),
            "cultural": ("ods-cultural-2026", 1),
        }
        notes = {note["axis"]: note for note in self.profile["axisNotes"]}
        self.assertEqual(set(notes), set(expected))
        for axis, (assessment_id, score) in expected.items():
            assessment = self.assessments[assessment_id]
            note = notes[axis]
            self.assertEqual(assessment["subject"], "ods")
            self.assertEqual(assessment["organization"], "ODS")
            self.assertEqual(assessment["axis"], axis)
            self.assertEqual(assessment["score"], score)
            self.assertEqual(assessment["since"], note["date"])
            self.assertEqual(assessment["decision"], "approved")
            self.assertEqual(assessment["status"], "scored")
            self.assertTrue(assessment["publishable"])
            self.assertEqual(assessment["evidence"]["url"], note["url"])
            self.assertTrue(assessment["evidence"]["author"])
            self.assertTrue(assessment["evidence"]["quote"])
            self.assertIn("Skóre se použije pouze u doloženého zastupování ODS", note["reason"])

    def test_official_profile_has_a_rights_documented_logo(self):
        self.assertEqual(self.image["image"], "/profily/ods.svg")
        self.assertEqual(self.image["license"], "Public domain")
        self.assertTrue((ROOT / "site/public/profily/ods.svg").is_file())


if __name__ == "__main__":
    unittest.main()
