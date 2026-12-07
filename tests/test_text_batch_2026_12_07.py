from datetime import date
import unittest

from scripts.verify_release import verify
from test_public_verification import edition


class TextBatch20261207Test(unittest.TestCase):
    def test_december_seven_keeps_the_tax_assessment_with_paq(self):
        data = edition("observed", end=date(2026, 12, 7))
        self.assertEqual((data["first"], data["last"], data["recovered"]),
                         ("2026-11-08", "2026-12-07", 30))
        episodes = {slot["id"]: ep for ep in data["broadcasts"] for slot in ep["slots"]}
        debate = episodes[21441269]
        self.assertEqual((debate["listedGuestCount"], debate["organizations"]), (2, ["PAQ Research"]))
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in debate["slots"]],
                         [(21441269, False), (21441334, True)])
        for first, repeat in ((21441167, 21441231), (21441173, 21441237)):
            self.assertEqual(episodes[first]["source"], episodes[repeat]["source"])
            self.assertTrue(next(slot["repeat"] for slot in episodes[repeat]["slots"] if slot["id"] == repeat))
        bundle = data["textReviews"]
        decisions = [row for row in bundle["decisions"] if row["recording"] == debate["source"]]
        self.assertEqual({(row["person"], row["axis"], row["status"], row["organization"],
                           row["assessment"], tuple(row["slots"])) for row in decisions}, {
            ("Petr Vilím", "economic", "relevant", "PAQ Research", "paq-research-economic-2025", ()),
            ("Petr Vilím", "cultural", "excluded", "PAQ Research", None, ()),
            ("Štěpán Křeček", "economic", "relevant", None, None, ()),
            ("Štěpán Křeček", "cultural", "excluded", None, None, ()),
        })
        score = bundle["assessments"]["paq-research-economic-2025"]
        self.assertEqual((score["subject"], score["status"], score["score"]), ("paq-research", "scored", 1))
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})
