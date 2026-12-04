import hashlib
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TextBatch20260803Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(
            (ROOT / "data/research/text-batches/2026-08-03.json").read_text()
        )
        cls.broadcast = json.loads(
            (ROOT / "data/research/broadcasts/2026-08-03.json").read_text()
        )[0]
        cls.images = json.loads(
            (ROOT / "data/research/profile-images.json").read_text()
        )

    def test_repeat_only_day_points_to_original_edition(self):
        self.assertEqual(self.broadcast["date"], "2026-07-14")
        self.assertEqual(len(self.broadcast["slots"]), 6)
        self.assertEqual(sum(slot["repeat"] for slot in self.broadcast["slots"]), 5)
        self.assertEqual(
            sum(slot["start"].startswith("2026-08-03") for slot in self.broadcast["slots"]),
            2,
        )

    def test_guests_presenter_and_authors_are_distinct(self):
        self.assertEqual(
            [credit["name"] for credit in self.broadcast["guestCredits"]],
            ["Lenka Desatová", "Jiří Horecký"],
        )
        guest_names = [credit["name"] for credit in self.broadcast["guestCredits"]]
        for non_guest in ("Lukáš Matoška", "jud"):
            self.assertNotIn(non_guest, guest_names)

    def test_new_and_existing_profiles_are_handled_separately(self):
        self.assertEqual(self.batch["guestProfiles"][0]["id"], "lenka-desatova")
        self.assertEqual(self.batch["guestProfilePatches"][0]["id"], "jiri-horecky")
        self.assertIn(
            "licenc",
            self.batch["guestProfiles"][0]["portraitNote"]["text"].lower(),
        )
        self.assertIn("mediálnímu využití", self.images["jiri-horecky"]["license"])

    def test_institutional_scores_have_correct_owners(self):
        assessments = {item["id"]: item for item in self.batch["assessments"]}
        self.assertEqual(
            assessments["rada-senioru-cr-economic-insufficient-2026-07"]["status"],
            "insufficient",
        )
        self.assertEqual(
            assessments["rada-senioru-cr-cultural-2026-07"]["score"], 1
        )
        self.assertEqual(
            assessments[
                "asociace-poskytovatelu-socialnich-sluzeb-cr-economic-2026-07"
            ]["score"],
            -1,
        )
        self.assertEqual(
            assessments[
                "asociace-poskytovatelu-socialnich-sluzeb-cr-cultural-2026-07"
            ]["score"],
            -1,
        )
        self.assertTrue(all(item["organization"] for item in assessments.values()))
        self.assertFalse(any(item["organization"] == "European Ageing Network" for item in assessments.values()))
        for item in assessments.values():
            canonical = json.dumps(
                item["evidence"],
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            )
            self.assertEqual(
                item["evidenceHash"],
                hashlib.sha256(canonical.encode()).hexdigest(),
            )

    def test_all_axis_decisions_are_relevant_and_traceable(self):
        self.assertEqual(len(self.batch["reviewedAppearances"]), 4)
        self.assertTrue(all(item["status"] == "relevant" for item in self.batch["reviewedAppearances"]))
        self.assertTrue(all(item["source"].startswith("https://") for item in self.batch["reviewedAppearances"]))
        self.assertTrue(all(item["assessment"] for item in self.batch["reviewedAppearances"]))

    def test_institutions_affiliations_and_logo_rights_are_explicit(self):
        self.assertEqual(
            {item["id"] for item in self.batch["institutions"]},
            {
                "rada-senioru-cr",
                "asociace-poskytovatelu-socialnich-sluzeb-cr",
                "european-ageing-network",
            },
        )
        self.assertTrue(all("logo" in item["finding"].lower() for item in self.batch["institutions"]))
        self.assertEqual(len(self.batch["affiliations"]), 3)


if __name__ == "__main__":
    unittest.main()
