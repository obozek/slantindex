from datetime import date
import unittest

from scripts.verify_release import verify
from test_public_verification import edition


class DecemberEveningTextBatchTest(unittest.TestCase):
    def test_december_repeats_keep_original_dates_and_only_documented_guest_credits(self):
        data = edition("observed", end=date(2026, 12, 6))
        by_slot = {slot["id"]: ep for ep in data["broadcasts"] for slot in ep["slots"]}
        edits = (
            (21441186, 21441210, "2026-10-11", 2),
            (21441175, 21441217, "2026-12-05", 1),
            (21441190, 21441220, "2026-09-06", None),
        )
        for first, last, original, guests in edits:
            ep = by_slot[first]
            self.assertEqual(ep["date"], original)
            self.assertEqual(ep.get("listedGuestCount"), guests)
            self.assertEqual(ep["organizations"], [])
            self.assertEqual([(slot["id"], slot["repeat"]) for slot in ep["slots"]],
                             [(first, True), (last, True)])

        self.assertNotIn("listedGuestCount", by_slot[21441212])
        self.assertFalse(by_slot[21441212]["slots"][0]["repeat"])
        decisions = [
            row for row in data["textReviews"]["decisions"]
            if row["recording"] in {by_slot[21441186]["source"], by_slot[21441175]["source"]}
        ]
        self.assertEqual(len(decisions), 6)
        self.assertEqual({row["person"] for row in decisions},
                         {"Sabina Addailamy", "Jakub Ježek", "Antonín Svoboda"})
        self.assertTrue(all(row["status"] == "awaiting" and row["assessment"] is None
                            and row["organization"] is None and not row["slots"] for row in decisions))
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})
