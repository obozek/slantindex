import hashlib
import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/research/text-batches/2026-12-09-univerzita-karlova-profile-axes.json"
PROFILES = ROOT / "data/research/public-guest-profiles.json"
IMAGES = ROOT / "data/research/profile-images.json"


class UniverzitaKarlovaProfileAxesBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(BATCH.read_text())
        cls.profile = cls.batch["institutions"][0]
        cls.assessments = {row["axis"]: row for row in cls.batch["assessments"]}
        cls.profiles = {row["id"]: row for row in json.loads(PROFILES.read_text())}
        cls.image = json.loads(IMAGES.read_text())["univerzita-karlova"]

    def test_profile_finishes_both_axes_and_limits_score_owner(self):
        self.assertEqual(self.profile["id"], "univerzita-karlova")
        notes = {note["axis"]: note for note in self.profile["axisNotes"]}
        self.assertEqual(set(notes), {"economic", "cultural"})
        self.assertIn("samotná afiliace akademika nestačí", notes["economic"]["reason"])
        self.assertIn("nikoli automaticky", notes["cultural"]["reason"])
        self.assertIn("Použije se jen", self.profile["finding"])

    def test_both_reviews_are_publishable_scored_and_hash_valid(self):
        self.assertEqual(set(self.assessments), {"economic", "cultural"})
        self.assertEqual(self.assessments["economic"]["score"], 1)
        self.assertEqual(self.assessments["cultural"]["score"], 1)
        for axis, assessment in self.assessments.items():
            with self.subTest(axis=axis):
                self.assertEqual(
                    (assessment["subject"], assessment["organization"]),
                    ("univerzita-karlova", "Univerzita Karlova"),
                )
                self.assertEqual((assessment["status"], assessment["decision"]),
                                 ("scored", "approved"))
                self.assertTrue(assessment["publishable"])
                digest = hashlib.sha256(json.dumps(
                    assessment["evidence"], ensure_ascii=False, sort_keys=True,
                    separators=(",", ":"),
                ).encode()).hexdigest()
                self.assertEqual(assessment["evidenceHash"], digest)

    def test_workplace_credit_does_not_claim_institutional_representation(self):
        appearance = next(
            row for row in self.profiles["david-klimes"]["appearances"]
            if row["institution"] == "univerzita-karlova"
            and row["date"] == "2026-09-19"
        )
        self.assertIn("nikoli jako mluvčí", appearance["roleNote"])
        self.assertIn("Vysokoškolský pedagog", appearance["affiliationRole"])

    def test_profile_keeps_public_domain_visual_with_source(self):
        self.assertEqual(self.image["license"], "Public domain")
        self.assertTrue(self.image["credit"])
        self.assertTrue(self.image["source"].startswith("https://commons.wikimedia.org/"))
        self.assertTrue((ROOT / "site/public/profily/univerzita-karlova.webp").is_file())


if __name__ == "__main__":
    unittest.main()
