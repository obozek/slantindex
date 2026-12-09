import hashlib
import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/research/text-batches/2026-12-09-fsv-uk-profile-axes.json"
IMAGES = ROOT / "data/research/profile-images.json"


class FsvUkProfileAxesBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(BATCH.read_text())
        cls.profile = cls.batch["institutions"][0]
        cls.assessments = {row["axis"]: row for row in cls.batch["assessments"]}
        cls.text_batches = [json.loads(path.read_text()) for path in
                            (ROOT / "data/research/text-batches").glob("*.json")]
        cls.images = json.loads(IMAGES.read_text())

    def test_profile_finishes_both_axes_and_limits_score_owner(self):
        self.assertEqual(self.profile["id"], "fsv-uk")
        notes = {note["axis"]: note for note in self.profile["axisNotes"]}
        self.assertEqual(set(notes), {"economic", "cultural"})
        self.assertIn("Samotná afiliace", notes["economic"]["reason"])
        self.assertIn("nikoli automaticky", notes["cultural"]["reason"])
        self.assertIn("Použije se jen", self.profile["finding"])

    def test_cultural_review_is_publishable_scored_and_hash_valid(self):
        assessment = self.assessments["cultural"]
        self.assertEqual(
            (assessment["subject"], assessment["organization"], assessment["axis"]),
            ("fsv-uk", "Fakulta sociálních věd Univerzity Karlovy", "cultural"),
        )
        self.assertEqual((assessment["status"], assessment["score"]), ("scored", 1))
        self.assertEqual((assessment["decision"], assessment["publishable"]),
                         ("approved", True))
        self.assertIn("uvnitř jedné instituce", assessment["reason"])
        self.assertIn("nestačí pro +2", assessment["counterevidence"])
        self._assert_hash(assessment)

    def test_economic_review_publishes_uncertainty_without_inventing_score(self):
        assessment = self.assessments["economic"]
        self.assertEqual((assessment["status"], assessment["score"]),
                         ("insufficient", None))
        self.assertEqual((assessment["decision"], assessment["publishable"]),
                         ("approved", True))
        self.assertIn("nelze přidělit", assessment["reason"])
        self.assertIn("byl domněnkou", assessment["counterevidence"])
        self._assert_hash(assessment)

    def test_affiliated_people_are_not_claimed_as_faculty_spokespeople(self):
        linked = {
            row["id"]
            for batch in self.text_batches
            for row in (batch.get("guestProfiles", []) +
                        batch.get("guestProfilePatches", []))
            if any(appearance.get("institution") == "fsv-uk"
                   for appearance in row.get("appearances", []))
        }
        self.assertGreaterEqual(len(linked), 7)
        for person in ("katerina-fuksova", "michal-smetana", "jakub-eberle",
                       "david-klimes", "vlastislav-briza"):
            self.assertIn(person, linked)
        self.assertIn("samotná pracovní afiliace nestačí", self.profile["finding"])

    def test_missing_logo_is_explicit_and_no_unlicensed_image_is_published(self):
        self.assertNotIn("fsv-uk", self.images)
        self.assertIn("písemným souhlasem", self.profile["finding"])
        self.assertIn("logo nekopíruje", self.profile["finding"])
        self.assertEqual(
            self.profile["logoRules"],
            "https://fsv.cuni.cz/pro-zamestnance/prezentace-fakulty/logo-design-manual",
        )

    def _assert_hash(self, assessment):
        digest = hashlib.sha256(json.dumps(
            assessment["evidence"], ensure_ascii=False, sort_keys=True,
            separators=(",", ":"),
        ).encode()).hexdigest()
        self.assertEqual(assessment["evidenceHash"], digest)


if __name__ == "__main__":
    unittest.main()
