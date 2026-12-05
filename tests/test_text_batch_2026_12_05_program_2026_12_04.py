import csv
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
DATE = "2026-12-04"
GUESTS = {
    "Kristina Roháčková",
    "Jakub Červinka",
    "Irena Kalhousová",
    "Eva Hladíková",
    "Lubomír Hladík",
    "Petr Koubský",
}
NEW_PROFILE_IDS = {
    "kristina-rohackova",
    "jakub-cervinka",
    "irena-kalhousova",
    "eva-hladikova",
    "lubomir-hladik",
}


class TextBatch20261205Program20261204Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(
            (ROOT / "data/research/text-batches/2026-12-05.json").read_text()
        )
        cls.broadcasts = json.loads(
            (ROOT / "data/research/broadcasts/2026-12-04.json").read_text()
        )
        with (ROOT / "data/research/schedules/daily/2026-12-04.csv").open(
            newline=""
        ) as handle:
            cls.schedule = list(csv.DictReader(handle))

    def test_four_editions_cover_nine_program_terms_and_five_reprises(self):
        self.assertEqual(len(self.broadcasts), 4)
        slots = [slot for item in self.broadcasts for slot in item["slots"]]
        self.assertEqual(len(slots), 9)
        self.assertEqual(sum(slot["repeat"] for slot in slots), 5)
        self.assertEqual(len({slot["id"] for slot in slots}), 9)
        schedule_ids = {int(row["id"]) for row in self.schedule}
        self.assertTrue({slot["id"] for slot in slots}.issubset(schedule_ids))

    def test_guests_are_separate_from_presenters_and_authors(self):
        guests = {
            credit["name"]
            for item in self.broadcasts
            for credit in item["guestCredits"]
        }
        self.assertEqual(guests, GUESTS)
        source_urls = {item["creditSource"] for item in self.broadcasts}
        editorial = {
            name
            for url, credits in self.batch["credits"].items()
            if url in source_urls
            for name in [*credits["presenters"], *credits["byline"]]
        }
        self.assertTrue(guests.isdisjoint(editorial))

    def test_new_profiles_patch_and_exact_institution_are_public(self):
        profile_ids = {item["id"] for item in self.batch["guestProfiles"]}
        patch_ids = {item["id"] for item in self.batch["guestProfilePatches"]}
        self.assertTrue(NEW_PROFILE_IDS.issubset(profile_ids))
        self.assertIn("petr-koubsky", patch_ids)
        institutions = {item["id"] for item in self.batch["institutions"]}
        self.assertIn("herzlovo-centrum-izraelskych-studii", institutions)
        affiliation = next(
            item for item in self.batch["affiliations"]
            if item["guest"] == "irena-kalhousova"
        )
        self.assertEqual(
            affiliation["institution"],
            "herzlovo-centrum-izraelskych-studii",
        )
        self.assertFalse(any(
            item["guest"] in {"eva-hladikova", "lubomir-hladik"}
            for item in self.batch["affiliations"]
        ))

    def test_twelve_axis_decisions_are_evidenced_exclusions_not_neutral_scores(self):
        reviews = [
            item for item in self.batch["reviewedAppearances"]
            if item["date"] == DATE
        ]
        self.assertEqual(len(reviews), 12)
        self.assertEqual({item["person"] for item in reviews}, GUESTS)
        self.assertEqual({item["axis"] for item in reviews}, {"economic", "cultural"})
        self.assertTrue(all(item["status"] == "excluded" for item in reviews))
        self.assertTrue(all(item["assessment"] is None for item in reviews))
        self.assertTrue(all(
            item["reason"] and item["source"] and item["quote"]
            and item["author"] and item["date"]
            for item in reviews
        ))
        self.assertFalse(any(
            item.get("score") == 0
            for item in self.batch["assessments"]
            if item.get("date") == DATE
        ))

    def test_multi_guest_editions_use_equal_share_but_single_guest_editions_do_not(self):
        reviews = [
            item for item in self.batch["reviewedAppearances"]
            if item["date"] == DATE
        ]
        multi = [
            item for item in reviews
            if item["person"] in {
                "Kristina Roháčková", "Jakub Červinka",
                "Eva Hladíková", "Lubomír Hladík",
            }
        ]
        single = [item for item in reviews if item not in multi]
        self.assertTrue(all(
            item["creditMethod"] == "equal-share"
            and item["participantCount"] == 2
            for item in multi
        ))
        self.assertTrue(all(
            "creditMethod" not in item and "participantCount" not in item
            for item in single
        ))


if __name__ == "__main__":
    unittest.main()
