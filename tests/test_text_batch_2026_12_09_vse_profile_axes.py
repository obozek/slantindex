import hashlib
import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/research/text-batches/2026-12-09-vse-profile-axes.json"
PROFILES = ROOT / "data/research/public-guest-profiles.json"


class VseProfileAxesBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(BATCH.read_text())
        cls.profile = cls.batch["institutions"][0]
        cls.assessments = {row["axis"]: row for row in cls.batch["assessments"]}
        cls.profiles = {row["id"]: row for row in json.loads(PROFILES.read_text())}
        cls.image = cls.batch["images"]["vysoka-skola-ekonomicka-v-praze"]

    def test_profile_finishes_both_axes_and_limits_score_owner(self):
        self.assertEqual(self.profile["id"], "vysoka-skola-ekonomicka-v-praze")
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
                    ("vysoka-skola-ekonomicka-v-praze",
                     "Vysoká škola ekonomická v Praze"),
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
        bittner = next(
            row for row in self.profiles["jan-bittner"]["appearances"]
            if row["institution"] == "vysoka-skola-ekonomicka-v-praze"
        )
        self.assertIn("ne jako mluvčí VŠE", bittner["roleNote"])
        hnat = next(
            row for row in self.profiles["pavel-hnat"]["appearances"]
            if row["institution"] == "vysoka-skola-ekonomicka-v-praze"
            and row["date"] == "2026-11-28"
        )
        self.assertIn("v první osobě", hnat["roleNote"])

    def test_profile_has_official_media_logo_with_terms(self):
        self.assertIn("pro média", self.image["license"])
        self.assertEqual(
            self.image["credit"],
            "Vysoká škola ekonomická v Praze, Oddělení marketingu a Public Relations",
        )
        self.assertTrue(self.image["source"].startswith("https://pr.vse.cz/"))
        self.assertTrue((ROOT / "site/public" / self.image["image"].lstrip("/")).is_file())


if __name__ == "__main__":
    unittest.main()
