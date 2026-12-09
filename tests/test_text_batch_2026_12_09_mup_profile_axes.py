import hashlib
import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/research/text-batches/2026-12-09-mup-profile-axes.json"
REVIEWS = ROOT / "data/research/reviewed-contributions.json"
IMAGES = ROOT / "data/research/profile-images.json"


class MupProfileAxesBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(BATCH.read_text())
        cls.profile = cls.batch["institutions"][0]
        cls.assessment = cls.batch["assessments"][0]
        reviews = json.loads(REVIEWS.read_text())
        cls.base_assessments = {row["id"]: row for row in reviews["assessments"]}
        cls.image = json.loads(IMAGES.read_text())["metropolitni-univerzita-praha"]

    def test_profile_explains_ownership_and_both_axis_outcomes(self):
        self.assertEqual(self.profile["id"], "metropolitni-univerzita-praha")
        self.assertIn("nikoli automaticky", self.profile["finding"])
        self.assertIn("Nedostatek podkladů", self.profile["finding"])
        notes = {note["axis"]: note for note in self.profile["axisNotes"]}
        self.assertEqual(set(notes), {"economic", "cultural"})
        self.assertIn("nelze poctivě odvodit", notes["economic"]["reason"])
        self.assertIn("není osobním skóre akademika", notes["cultural"]["reason"])

    def test_new_economic_review_is_publishable_but_has_no_invented_score(self):
        assessment = self.assessment
        self.assertEqual(
            (assessment["subject"], assessment["organization"], assessment["axis"]),
            ("metropolitni-univerzita-praha", "Metropolitní univerzita Praha", "economic"),
        )
        self.assertEqual((assessment["status"], assessment["score"]), ("insufficient", None))
        self.assertEqual((assessment["decision"], assessment["publishable"]), ("approved", True))
        digest = hashlib.sha256(json.dumps(
            assessment["evidence"], ensure_ascii=False, sort_keys=True,
            separators=(",", ":"),
        ).encode()).hexdigest()
        self.assertEqual(assessment["evidenceHash"], digest)

    def test_cultural_note_matches_existing_approved_score(self):
        assessment = self.base_assessments["metropolitni-univerzita-praha-cultural-2024"]
        note = next(row for row in self.profile["axisNotes"] if row["axis"] == "cultural")
        self.assertEqual((assessment["score"], assessment["status"]), (1, "scored"))
        self.assertEqual(assessment["decision"], "approved")
        self.assertTrue(assessment["publishable"])
        self.assertEqual(assessment["evidence"]["url"], note["url"])

    def test_profile_keeps_rights_documented_visual(self):
        self.assertEqual(self.image["license"], "CC BY-SA 4.0")
        self.assertTrue(self.image["credit"])
        self.assertTrue((ROOT / "site/public" / self.image["image"].lstrip("/")).is_file())


if __name__ == "__main__":
    unittest.main()
