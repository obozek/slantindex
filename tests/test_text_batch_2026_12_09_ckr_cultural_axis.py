import hashlib
import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/research/text-batches/2026-12-09-ckr-cultural-axis.json"


class CkrCulturalAxisBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(BATCH.read_text())
        cls.profile = cls.batch["institutions"][0]
        cls.assessment = cls.batch["assessments"][0]
        cls.text_batches = [
            json.loads(path.read_text())
            for path in (ROOT / "data/research/text-batches").glob("*.json")
        ]

    def test_profile_separates_scored_and_unresolved_axes(self):
        self.assertEqual(self.profile["id"], "ceska-konference-rektoru")
        notes = {note["axis"]: note for note in self.profile["axisNotes"]}
        self.assertEqual(set(notes), {"economic", "cultural"})
        self.assertIn("kulturní skóre +1", self.profile["finding"])
        self.assertIn("nedostatek podkladů", self.profile["finding"])
        self.assertIn("nikoli automaticky Milanu Pospíšilovi", self.profile["finding"])

    def test_cultural_score_is_approved_targeted_expansion(self):
        self.assertEqual(
            (self.assessment["subject"], self.assessment["organization"], self.assessment["axis"]),
            ("ceska-konference-rektoru", "Česká konference rektorů", "cultural"),
        )
        self.assertEqual((self.assessment["status"], self.assessment["score"]), ("scored", 1))
        self.assertEqual(
            (self.assessment["decision"], self.assessment["publishable"]),
            ("approved", True),
        )
        self.assertIn("účastnit se i neúčastnit", self.assessment["reason"])
        self.assertIn("nestačí pro +2", self.assessment["counterevidence"])

    def test_assessment_evidence_hash_is_reproducible(self):
        digest = hashlib.sha256(json.dumps(
            self.assessment["evidence"], ensure_ascii=False, sort_keys=True,
            separators=(",", ":"),
        ).encode()).hexdigest()
        self.assertEqual(self.assessment["evidenceHash"], digest)

    def test_appearance_revision_is_relevant_and_uses_institution_score(self):
        rows = [
            row
            for batch in self.text_batches
            for row in batch.get("reviewedAppearances", [])
            if row.get("person") == "Milan Pospíšil"
            and row.get("organization") == "Česká konference rektorů"
            and row.get("axis") == "cultural"
            and row.get("date") == "2026-12-01"
        ]
        self.assertEqual({row["revision"] for row in rows}, {1, 2})
        latest = max(rows, key=lambda row: row["revision"])
        self.assertEqual(
            (latest["status"], latest["assessment"]),
            ("relevant", "ceska-konference-rektoru-cultural-civic-participation-2026"),
        )
        self.assertIn("nejde o Pospíšilovo osobní skóre", latest["reason"])
        self.assertEqual(latest["previousRevision"], 1)

    def test_cro_scope_and_official_position_are_distinct_sources(self):
        decision = self.batch["reviewedAppearances"][0]
        self.assertTrue(decision["source"].startswith("https://dvojka.rozhlas.cz/"))
        self.assertTrue(decision["scopeSource"].startswith("https://www.mujrozhlas.cz/"))
        self.assertTrue(self.assessment["evidence"]["url"].startswith("https://www.crc.muni.cz/"))
        self.assertIn("občanskou angažovanost", decision["quote"])
        self.assertIn("právo studentek a studentů", self.assessment["evidence"]["quote"])

    def test_missing_rights_cleared_logo_remains_explicit(self):
        images = {
            key: value
            for batch in self.text_batches
            for key, value in batch.get("images", {}).items()
        }
        self.assertNotIn("ceska-konference-rektoru", images)
        self.assertIn("nikoli oprávnění k jeho převzetí", self.profile["finding"])


if __name__ == "__main__":
    unittest.main()
