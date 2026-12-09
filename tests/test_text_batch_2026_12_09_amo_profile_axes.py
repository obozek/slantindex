import hashlib
import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/research/text-batches/2026-12-09-amo-profile-axes.json"


class AmoProfileAxesBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(BATCH.read_text())
        cls.profile = cls.batch["institutions"][0]
        cls.assessments = {row["axis"]: row for row in cls.batch["assessments"]}

    def test_profile_covers_both_axes_without_inventing_scores(self):
        self.assertEqual(self.profile["id"], "amo")
        notes = {note["axis"]: note for note in self.profile["axisNotes"]}
        self.assertEqual(set(notes), {"economic", "cultural"})
        self.assertEqual(set(self.assessments), {"economic", "cultural"})
        for assessment in self.assessments.values():
            self.assertEqual((assessment["status"], assessment["score"]), ("insufficient", None))
            self.assertTrue(assessment["publishable"])

    def test_score_owner_and_person_institution_boundary_are_explicit(self):
        self.assertIn("patří AMO", self.profile["finding"])
        for name in ("Pavlu Havlíčkovi", "Petru Boháčkovi", "Vendule Kazlauskas"):
            self.assertIn(name, self.profile["finding"])
        self.assertIn("jednotlivým autorům", self.profile["finding"])

    def test_cultural_values_are_not_overstated_as_policy_score(self):
        assessment = self.assessments["cultural"]
        self.assertIn("Obecná hodnotová orientace nestačí", assessment["reason"])
        self.assertIn("neumožňuje převést na +1 nebo +2", assessment["counterevidence"])

    def test_economic_mission_is_not_confused_with_fiscal_policy(self):
        assessment = self.assessments["economic"]
        self.assertIn("celkové výše daní", assessment["reason"])
        self.assertIn("provozní zásadu", assessment["counterevidence"])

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
        expected = {"pavel-havlicek", "petr-bohacek", "vendula-kazlauskas"}
        self.assertEqual(patches, expected)
        self.assertEqual(sources, expected)
        self.assertTrue(all(row["url"].startswith("https://amo.cz/") for row in self.batch["profileSources"]))

    def test_unlicensed_portraits_and_logo_are_not_copied(self):
        self.assertNotIn("images", self.batch)
        self.assertIn("neuvádí licenci", self.profile["finding"])
        self.assertTrue(self.profile["logoRules"].endswith("/logo"))


if __name__ == "__main__":
    unittest.main()
