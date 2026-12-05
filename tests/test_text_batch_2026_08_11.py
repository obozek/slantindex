import json
import unittest

from slantindex.release import ROOT


class HeatAdaptationDebateTest(unittest.TestCase):
    def test_guest_credits_repeats_and_axis_decisions(self):
        research = ROOT / "data/research"
        episode, = json.loads((research / "broadcasts/2026-08-11.json").read_text())
        batch = json.loads((research / "text-batches/2026-08-11.json").read_text())
        guests = {credit["name"] for credit in episode["guestCredits"]}
        self.assertEqual(guests, {"Radka Vladyková", "Katarína Svitková"})
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]], [
            (21198933, False), (21198963, True), (21198997, True), (21199017, True),
        ])
        decisions = batch["reviewedAppearances"]
        self.assertEqual(len(decisions), 4)
        self.assertEqual({(item["person"], item["axis"], item["status"]) for item in decisions}, {
            (person, axis, status) for person in guests
            for axis, status in (("economic", "relevant"), ("cultural", "excluded"))
        })
        self.assertTrue(all(item["edition"] == episode["source"] for item in decisions))
        self.assertTrue(all(item["source"] == episode["creditSource"] for item in decisions))
        self.assertEqual({(item["creditMethod"], item["participantCount"]) for item in decisions}, {("equal-share", 2)})
        self.assertEqual({(item["subject"], item["status"], item["score"]) for item in batch["assessments"]}, {
            ("svaz-mest-a-obci-cr", "insufficient", None), ("katarina-svitkova", "insufficient", None),
        })
