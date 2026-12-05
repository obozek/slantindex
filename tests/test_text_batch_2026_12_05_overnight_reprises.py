import csv
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
DATE = "2026-12-04"
EXPECTED = {
    21440932: "Dvacet minut Radiožurnálu",
    21440933: "Vinohradská 12",
    21440936: "Jak to vidí...",
    21440938: "Osobnost Plus",
    21440940: "Hovory",
    21440942: "Názory a argumenty",
    21440944: "Portréty",
    21440946: "Pro a proti",
    21440948: "Návraty časem",
    21440950: "Interview Plus",
    21440951: "Názory a argumenty",
}


class TextBatch20261205OvernightReprisesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.broadcasts = json.loads(
            (ROOT / "data/research/broadcasts/2026-12-03.json").read_text()
        )
        with (ROOT / f"data/research/schedules/daily/{DATE}.csv").open(
            newline=""
        ) as handle:
            cls.schedule = {
                int(row["id"]): row for row in csv.DictReader(handle)
            }

    def test_eleven_overnight_terms_are_paired_to_the_previous_editions(self):
        matched = {
            slot["id"]: (item, slot)
            for item in self.broadcasts
            for slot in item["slots"]
            if slot["id"] in EXPECTED
        }
        self.assertEqual(set(matched), set(EXPECTED))
        for slot_id, show in EXPECTED.items():
            item, slot = matched[slot_id]
            schedule = self.schedule[slot_id]
            self.assertEqual(item["show"], show)
            self.assertEqual(schedule["title"], show)
            self.assertEqual(slot["start"], schedule["since"])
            self.assertEqual(slot["end"], schedule["till"])
            self.assertTrue(slot["repeat"])
            self.assertEqual(schedule["repetition"], "1")

    def test_reprises_keep_the_existing_text_credit_and_episode_date(self):
        matched = [
            item
            for item in self.broadcasts
            if any(slot["id"] in EXPECTED for slot in item["slots"])
        ]
        self.assertEqual(len(matched), 10)
        self.assertTrue(all(item["source"].startswith("https://") for item in matched))
        self.assertTrue(all(item["creditSource"].startswith("https://") for item in matched))
        self.assertTrue(all(item["date"] != DATE for item in matched))

    def test_no_presenter_or_author_is_promoted_to_guest(self):
        by_show = {item["show"]: item for item in self.broadcasts}
        self.assertNotIn("guestCredits", by_show["Názory a argumenty"])
        self.assertNotIn("guestCredits", by_show["Portréty"])
        self.assertNotIn("guestCredits", by_show["Návraty časem"])


if __name__ == "__main__":
    unittest.main()
