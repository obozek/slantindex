import hashlib
import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/research/text-batches/2026-12-09-vybor-zdravotnictvi-profile-axes.json"


class VyborZdravotnictviProfileAxesBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(BATCH.read_text())
        cls.profile = cls.batch["institutions"][0]
        cls.assessments = {row["axis"]: row for row in cls.batch["assessments"]}
        cls.text_batches = [
            json.loads(path.read_text())
            for path in (ROOT / "data/research/text-batches").glob("*.json")
        ]

    def test_profile_finishes_both_axes_and_limits_score_owner(self):
        self.assertEqual(
            self.profile["id"], "vybor-pro-zdravotnictvi-poslanecke-snemovny"
        )
        notes = {note["axis"]: note for note in self.profile["axisNotes"]}
        self.assertEqual(set(notes), {"economic", "cultural"})
        self.assertIn("nepřenáší se na jednotlivé členy", notes["economic"]["reason"])
        self.assertIn("nedostatečný", notes["cultural"]["reason"])
        self.assertIn("mandát mluvit za výbor", self.profile["finding"])

    def test_economic_score_is_approved_limited_increase(self):
        assessment = self.assessments["economic"]
        self.assertEqual((assessment["status"], assessment["score"]), ("scored", 1))
        self.assertEqual(
            (assessment["decision"], assessment["publishable"]), ("approved", True)
        )
        self.assertIn("21 miliard", assessment["reason"])
        self.assertIn("nestačí pro +2", assessment["counterevidence"])

    def test_cultural_review_publishes_uncertainty_without_inventing_score(self):
        assessment = self.assessments["cultural"]
        self.assertEqual(
            (assessment["status"], assessment["score"]), ("insufficient", None)
        )
        self.assertEqual(
            (assessment["decision"], assessment["publishable"]), ("approved", True)
        )
        self.assertIn("nelze kulturní skóre přidělit", assessment["reason"])

    def test_assessment_evidence_hashes_are_reproducible(self):
        for assessment in self.assessments.values():
            digest = hashlib.sha256(json.dumps(
                assessment["evidence"], ensure_ascii=False, sort_keys=True,
                separators=(",", ":"),
            ).encode()).hexdigest()
            self.assertEqual(assessment["evidenceHash"], digest)

    def test_four_people_remain_affiliates_not_committee_representatives(self):
        linked = set()
        represented = set()
        for batch in self.text_batches:
            for row in batch.get("guestProfiles", []) + batch.get("guestProfilePatches", []):
                for appearance in row.get("appearances", []):
                    if appearance.get("otherAffiliation", {}).get("institution") == self.profile["id"]:
                        linked.add(row["id"])
                    if appearance.get("institution") == self.profile["id"]:
                        represented.add(row["id"])
        self.assertTrue({
            "jiri-masek", "zdenka-nemeckova-crkvenjas", "vaclav-platenik", "jan-sila"
        }.issubset(linked))
        self.assertFalse({
            "jiri-masek", "zdenka-nemeckova-crkvenjas", "vaclav-platenik", "jan-sila"
        } & represented)

    def test_missing_rights_cleared_logo_is_explicit_and_not_invented(self):
        images = {
            key: value
            for batch in self.text_batches
            for key, value in batch.get("images", {}).items()
        }
        self.assertNotIn(self.profile["id"], images)
        self.assertIn("nemá samostatné logo", self.profile["finding"])


if __name__ == "__main__":
    unittest.main()
