import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TextBatch20261202ProfilesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(
            (ROOT / "data/research/text-batches/2026-12-02.json").read_text()
        )
        cls.broadcasts = json.loads(
            (ROOT / "data/research/broadcasts/2026-12-02.json").read_text()
        )

    def test_two_missing_editions_cover_five_schedule_terms(self):
        editions = [
            item for item in self.broadcasts
            if item["show"] in {"Osobnost Plus", "Dvacet minut Radiožurnálu"}
        ]
        self.assertEqual(len(editions), 2)
        slots = [slot for item in editions for slot in item["slots"]]
        self.assertEqual(len(slots), 5)
        self.assertEqual(sum(slot["repeat"] for slot in slots), 3)
        self.assertEqual(len({slot["id"] for slot in slots}), 5)

    def test_guests_are_not_presenters_or_authors(self):
        editions = [
            item for item in self.broadcasts
            if item["show"] in {"Osobnost Plus", "Dvacet minut Radiožurnálu"}
        ]
        guests = {
            credit["name"] for item in editions for credit in item["guestCredits"]
        }
        self.assertEqual(guests, {"Tomáš Sedláček", "Miroslav Singer"})
        editorial = {
            name
            for url, item in self.batch["credits"].items()
            if "9660478" in url or "9660369" in url
            for name in [item["presenter"], *item["byline"]]
        }
        self.assertTrue(guests.isdisjoint(editorial))

    def test_profiles_affiliation_and_institution_are_public(self):
        profiles = {item["id"]: item for item in self.batch["guestProfiles"]}
        self.assertTrue({"tomas-sedlacek", "miroslav-singer"}.issubset(profiles))
        self.assertEqual(
            profiles["miroslav-singer"]["appearances"][0]["institution"],
            "urad-vlady-cr",
        )
        self.assertIn(
            "urad-vlady-cr", {item["id"] for item in self.batch["institutions"]}
        )
        affiliation = next(
            item for item in self.batch["affiliations"]
            if item["guest"] == "miroslav-singer"
        )
        self.assertEqual(affiliation["institution"], "urad-vlady-cr")

    def test_personal_score_does_not_transfer_to_institution(self):
        assessments = {item["id"]: item for item in self.batch["assessments"]}
        singer = assessments["miroslav-singer-economic-2026-12"]
        self.assertEqual((singer["subject"], singer["organization"], singer["score"]),
                         ("miroslav-singer", None, -1))
        self.assertFalse(any(
            item["subject"] == "urad-vlady-cr"
            for item in self.batch["assessments"]
        ))

    def test_insufficient_evidence_is_not_invented_and_cultural_topics_are_excluded(self):
        sedlacek = next(
            item for item in self.batch["assessments"]
            if item["subject"] == "tomas-sedlacek"
        )
        self.assertEqual((sedlacek["status"], sedlacek["score"]),
                         ("insufficient", None))
        reviews = [
            item for item in self.batch["reviewedAppearances"]
            if item["person"] in {"Tomáš Sedláček", "Miroslav Singer"}
        ]
        self.assertEqual(sum(item["status"] == "relevant" for item in reviews), 2)
        self.assertEqual(sum(item["status"] == "excluded" for item in reviews), 2)
        self.assertTrue(all(
            item["assessment"] is None
            for item in reviews if item["status"] == "excluded"
        ))


if __name__ == "__main__":
    unittest.main()
