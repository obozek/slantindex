import csv
import json
from pathlib import Path
import unittest

from slantindex.reviewed_contributions import reviewed_window


ROOT = Path(__file__).resolve().parents[1] / "data/research"
AXES = ("economic", "cultural")


class VinohradskaDecemberTests(unittest.TestCase):
    def setUp(self):
        self.editions = json.loads((ROOT / "broadcasts/2026-12-02-vinohradska-12.json").read_text())

    def test_guest_credits_and_repeats_follow_the_plus_schedule(self):
        batch = json.loads((ROOT / "text-batches/2026-12-05-vinohradska-12.json").read_text())
        for edition, guest, expected_slots in zip(self.editions, batch["guestProfiles"], (
            [21440639, 21440689, 21440709], [21440752, 21440802, 21440820],
        ), strict=True):
            self.assertEqual(edition["organizations"], [])
            self.assertTrue(guest["appearances"][0]["workplace"])
            source = edition["creditSource"]
            self.assertEqual(edition["guestCredits"][0]["name"], guest["name"])
            self.assertEqual(batch["credits"][source]["guests"], [guest["name"]])
            self.assertEqual(batch["credits"][source]["presenters"], ["Matěj Skalický"])
            self.assertEqual(batch["credits"][source]["byline"], ["Matěj Skalický"])
            self.assertEqual([slot["id"] for slot in edition["slots"]], expected_slots)
            self.assertEqual([slot["repeat"] for slot in edition["slots"]], [False, True, True])
            for slot in edition["slots"]:
                day = slot["start"][:10]
                with (ROOT / f"schedules/daily/{day}.csv").open() as programme:
                    row, = (r for r in csv.DictReader(programme) if int(r["id"]) == slot["id"])
                self.assertEqual((row["title"], row["since"], row["till"], row["repetition"] == "1"),
                                 (edition["show"], slot["start"], slot["end"], slot["repeat"]))

    def test_relevance_without_an_assessment_keeps_the_credited_weight_eligible(self):
        bundle = reviewed_window(ROOT, None, self.editions, [], None, True)
        self.assertEqual(len(bundle["decisions"]), 4)
        self.assertEqual(bundle["assessments"], {})
        for decision in bundle["decisions"]:
            self.assertEqual((decision["status"], decision["assessment"], decision["slots"]),
                             ("relevant", None, []))

        # Arbitrary weights check the calculation without assigning broadcast time.
        first, _ = self.editions
        audit = {"minutes": 10, "approved": {axis: {} for axis in AXES}}
        summary = {"axes": {axis: {} for axis in AXES}}
        reviewed_window(ROOT, audit, [first], [{
            "recording": first["source"], "slotId": first["slots"][0]["id"],
            "externalGuests": 1, "minutes": 7,
        }], summary, True)
        for axis in AXES:
            reading = summary["axes"][axis]["time"]
            self.assertEqual(reading["eligible"], 600)
            self.assertEqual(reading["excluded"], 0)
            self.assertEqual(audit["approved"][axis]["coverage"], 0)
            self.assertEqual(reading["missing"], {"insufficient": 420, "unclassified": 180})
