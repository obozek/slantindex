import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TextBatch20260804Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(
            (ROOT / "data/research/text-batches/2026-08-04.json").read_text()
        )
        cls.broadcast = json.loads(
            (ROOT / "data/research/broadcasts/2026-08-04.json").read_text()
        )[0]

    def test_guest_roles_mentions_and_repeats_are_distinct(self):
        self.assertEqual(
            [credit["name"] for credit in self.broadcast["guestCredits"]],
            ["Petra Mazancová", "Martin Šmahel"],
        )
        for non_guest in ("Šárka Fenyková", "Andrej Babiš", "Tomio Okamura"):
            self.assertNotIn(non_guest, self.broadcast["guestCredits"])
        self.assertEqual(len(self.broadcast["slots"]), 3)
        self.assertEqual(sum(slot["repeat"] for slot in self.broadcast["slots"]), 2)

    def test_personal_cultural_scores_do_not_transfer_to_institutions(self):
        assessments = {item["subject"]: item for item in self.batch["assessments"]}
        self.assertEqual(assessments["petra-mazancova"]["score"], -1)
        self.assertEqual(assessments["martin-smahel"]["score"], 0)
        self.assertTrue(all(item["organization"] is None for item in assessments.values()))
        self.assertTrue(all(item["status"] == "scored" for item in assessments.values()))

    def test_economic_exclusions_are_sourced(self):
        exclusions = [
            claim for claim in self.batch["reviewedAppearances"]
            if claim["axis"] == "economic"
        ]
        self.assertEqual(len(exclusions), 2)
        self.assertTrue(all(claim["status"] == "excluded" for claim in exclusions))
        self.assertTrue(all(claim.get("scopeSource") for claim in exclusions))

    def test_profiles_institutions_and_image_rights_are_explicit(self):
        self.assertEqual(
            {profile["id"] for profile in self.batch["guestProfiles"]},
            {"petra-mazancova", "martin-smahel"},
        )
        self.assertEqual(
            {institution["id"] for institution in self.batch["institutions"]},
            {
                "ucitelska-platforma",
                "zakladni-skola-pod-beckovem",
                "zakladni-skola-planany",
            },
        )
        self.assertTrue(all("licenc" in profile["portraitNote"]["text"] for profile in self.batch["guestProfiles"]))
        self.assertTrue(all("logo" in institution["finding"].lower() for institution in self.batch["institutions"]))

    def test_affiliations_cover_the_roles_valid_at_the_appearance(self):
        pairs = {(item["guest"], item["institution"]) for item in self.batch["affiliations"]}
        self.assertEqual(
            pairs,
            {
                ("petra-mazancova", "ucitelska-platforma"),
                ("petra-mazancova", "zakladni-skola-pod-beckovem"),
                ("martin-smahel", "zakladni-skola-planany"),
            },
        )
        self.assertTrue(all(item["source"].startswith("https://") for item in self.batch["affiliations"]))


if __name__ == "__main__":
    unittest.main()
