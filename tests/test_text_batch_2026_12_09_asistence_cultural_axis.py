import hashlib
import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/research/text-batches/2026-12-09-asistence-cultural-axis.json"


class AsistenceCulturalAxisBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(BATCH.read_text())
        cls.profile = cls.batch["institutions"][0]
        cls.assessment = cls.batch["assessments"][0]
        cls.text_batches = [
            json.loads(path.read_text())
            for path in (ROOT / "data/research/text-batches").glob("*.json")
        ]

    def test_profile_finishes_both_axes_and_separates_score_owner(self):
        self.assertEqual(self.profile["id"], "asistence")
        notes = {note["axis"]: note for note in self.profile["axisNotes"]}
        self.assertEqual(set(notes), {"economic", "cultural"})
        self.assertIn("+1, nikoli +2", self.profile["finding"])
        self.assertIn("nejsou automaticky osobním skóre", self.profile["finding"])
        self.assertIn("svobodného života doma", notes["cultural"]["reason"])

    def test_cultural_score_is_approved_targeted_expansion(self):
        assessment = self.assessment
        self.assertEqual(
            (assessment["subject"], assessment["organization"], assessment["axis"]),
            ("asistence", "Asistence", "cultural"),
        )
        self.assertEqual((assessment["status"], assessment["score"]), ("scored", 1))
        self.assertEqual(
            (assessment["decision"], assessment["publishable"]), ("approved", True)
        )
        self.assertIn("reálně si zvolit život doma", assessment["reason"])
        self.assertIn("nestačí pro +2", assessment["counterevidence"])

    def test_assessment_evidence_hash_is_reproducible(self):
        digest = hashlib.sha256(json.dumps(
            self.assessment["evidence"], ensure_ascii=False, sort_keys=True,
            separators=(",", ":"),
        ).encode()).hexdigest()
        self.assertEqual(self.assessment["evidenceHash"], digest)

    def test_cultural_appearance_revision_supersedes_awaiting_review(self):
        rows = [
            row
            for batch in self.text_batches
            for row in batch.get("reviewedAppearances", [])
            if row.get("person") == "Erik Čipera"
            and row.get("organization") == "Asistence"
            and row.get("axis") == "cultural"
            and row.get("date") == "2026-11-25"
        ]
        self.assertEqual({row["revision"] for row in rows}, {1, 2})
        latest = max(rows, key=lambda row: row["revision"])
        self.assertEqual(
            (latest["status"], latest["assessment"]),
            ("relevant", "asistence-cultural-independent-living-2022"),
        )
        self.assertTrue(latest["source"].startswith("https://radiozurnal.rozhlas.cz/"))

    def test_cro_identifies_guest_role_and_represented_institution(self):
        profiles = [
            profile
            for batch in self.text_batches
            for profile in batch.get("guestProfiles", []) + batch.get("guestProfilePatches", [])
            if profile.get("id") == "erik-cipera"
        ]
        appearances = [
            appearance
            for profile in profiles
            for appearance in profile.get("appearances", [])
            if appearance.get("date") == "2026-11-25"
        ]
        self.assertTrue(appearances)
        self.assertTrue(any(row.get("institution") == "asistence" for row in appearances))
        self.assertTrue(any("ředitel" in row.get("affiliationRole", "").lower() for row in appearances))
        self.assertTrue(any("ředitel" in profile.get("description", "").lower() for profile in profiles))

    def test_economic_and_cultural_reasons_remain_separate(self):
        assessments = {
            item["id"]: item
            for batch in self.text_batches
            for item in batch.get("assessments", [])
        }
        economic = assessments["asistence-economic-2026"]
        self.assertEqual((economic["axis"], economic["score"]), ("economic", 1))
        self.assertEqual((self.assessment["axis"], self.assessment["score"]), ("cultural", 1))
        self.assertIn("kulturní skóre však nestojí na jeho výši", self.assessment["counterevidence"])

    def test_missing_rights_cleared_logo_is_explicit_and_not_invented(self):
        images = {
            key: value
            for batch in self.text_batches
            for key, value in batch.get("images", {}).items()
        }
        self.assertNotIn("asistence", images)
        self.assertIn("licenci neposkytuje", self.profile["finding"])


if __name__ == "__main__":
    unittest.main()
