import hashlib
import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/research/text-batches/2026-12-09-masarykova-univerzita-profile-axes.json"
REVIEWS = ROOT / "data/research/reviewed-contributions.json"
PROFILES = ROOT / "data/research/public-guest-profiles.json"
IMAGES = ROOT / "data/research/profile-images.json"


class MasarykovaUniverzitaProfileAxesBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(BATCH.read_text())
        cls.profile = cls.batch["institutions"][0]
        cls.economic = cls.batch["assessments"][0]
        reviews = json.loads(REVIEWS.read_text())
        cls.base_assessments = {row["id"]: row for row in reviews["assessments"]}
        cls.profiles = {row["id"]: row for row in json.loads(PROFILES.read_text())}
        cls.image = json.loads(IMAGES.read_text())["masarykova-univerzita"]

    def test_profile_finishes_both_axes_and_limits_score_owner(self):
        self.assertEqual(self.profile["id"], "masarykova-univerzita")
        notes = {note["axis"]: note for note in self.profile["axisNotes"]}
        self.assertEqual(set(notes), {"economic", "cultural"})
        self.assertIn("samotná afiliace zaměstnance nestačí", notes["economic"]["reason"])
        self.assertIn("nikoli automaticky", notes["cultural"]["reason"])
        self.assertIn("Použije se jen", self.profile["finding"])

    def test_new_economic_review_is_publishable_scored_and_hash_valid(self):
        assessment = self.economic
        self.assertEqual(
            (assessment["subject"], assessment["organization"], assessment["axis"]),
            ("masarykova-univerzita", "Masarykova univerzita", "economic"),
        )
        self.assertEqual((assessment["status"], assessment["score"]), ("scored", 1))
        self.assertEqual((assessment["decision"], assessment["publishable"]),
                         ("approved", True))
        self.assertIn("jeden sektor", assessment["reason"])
        digest = hashlib.sha256(json.dumps(
            assessment["evidence"], ensure_ascii=False, sort_keys=True,
            separators=(",", ":"),
        ).encode()).hexdigest()
        self.assertEqual(assessment["evidenceHash"], digest)

    def test_cultural_note_matches_existing_approved_score(self):
        assessment = self.base_assessments["masarykova-univerzita-cultural-2026"]
        note = next(row for row in self.profile["axisNotes"] if row["axis"] == "cultural")
        self.assertEqual((assessment["score"], assessment["status"]), (1, "scored"))
        self.assertEqual(assessment["decision"], "approved")
        self.assertTrue(assessment["publishable"])
        self.assertEqual(assessment["evidence"]["url"], note["url"])

    def test_affiliated_academics_are_not_claimed_as_university_spokespeople(self):
        kopecek = next(row for row in self.profiles["lubomir-kopecek"]["appearances"]
                       if row["date"] == "2026-11-30")
        self.assertIn("Zastupování univerzity", kopecek["roleNote"])
        mares = next(row for row in self.profiles["miroslav-mares"]["appearances"]
                     if row["institution"] == "masarykova-univerzita")
        self.assertIn("jediného hosta", mares["roleNote"])
        self.assertIn("Lubomíra Kopečka", self.profile["finding"])
        self.assertIn("Miroslava Mareše", self.profile["finding"])

    def test_profile_keeps_public_domain_logo_with_credit(self):
        self.assertEqual(self.image["license"], "Public domain")
        self.assertEqual(self.image["credit"], "Studio Najbrt")
        self.assertTrue(self.image["source"].startswith("https://commons.wikimedia.org/"))
        self.assertTrue((ROOT / "site/public" / self.image["image"].lstrip("/")).is_file())


if __name__ == "__main__":
    unittest.main()
