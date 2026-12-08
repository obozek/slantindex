from datetime import date
import unittest

from scripts.verify_release import verify
from test_public_verification import edition


class TextBatch20261206Test(unittest.TestCase):
    def test_december_six_replays_three_editions_and_keeps_affiliation_out_of_scores(self):
        day = "2026-12-06"
        data = edition("observed", end=date.fromisoformat(day))
        episodes = {slot["id"]: ep for ep in data["broadcasts"] for slot in ep["slots"]}
        bundle = data["textReviews"]
        for id_, slots, count in (
            (21441167, [(21441167, False)], 2),
            (21441173, [(21441173, False), (21441215, True)], 1),
            (21441180, [(21441180, False)], 3),
        ):
            ep = episodes[id_]
            self.assertEqual([(slot["id"], slot["repeat"]) for slot in ep["slots"]], slots)
            self.assertEqual((ep["listedGuestCount"], ep["organizations"]), (count, []))
            reviews = [row for row in bundle["decisions"] if row["recording"] == ep["source"]]
            self.assertEqual(len(reviews), 2 * count)
            self.assertTrue(all(not row["slots"] and row["organization"] is None for row in reviews))
            assessed = [row for row in reviews if row["assessment"] is not None]
            if id_ == 21441180:
                self.assertEqual([(row["person"], row["axis"], row["assessment"])
                                  for row in assessed],
                                 [("Markéta Švarcová", "cultural", "marketa-svarcova-cultural-2025")])
            else:
                self.assertEqual(assessed, [])
        expected = {
            ("Markéta Švarcová", "economic"): "awaiting",
            ("Markéta Švarcová", "cultural"): "relevant",
            ("Tomáš Klvaňa", "cultural"): "relevant",
            ("Věra Fejtová", "economic"): "excluded",
        }
        for row in bundle["decisions"]:
            key = row["person"], row["axis"]
            if row["recording"] == episodes[21441180]["source"] and key in expected:
                self.assertEqual(row["status"], expected.pop(key))
        self.assertFalse(expected)
        cultural = next(row for row in bundle["decisions"] if row["recording"] == episodes[21441180]["source"]
                        and row["person"] == "Markéta Švarcová" and row["axis"] == "cultural")
        first, second = cultural["corrections"]
        self.assertEqual((first["fromStatus"], first["toStatus"]), ("awaiting", "relevant"))
        self.assertEqual(first["source"], "https://www.psp.cz/sqw/historie.sqw?o=10&t=301")
        self.assertEqual((second["fromAssessment"], second["toAssessment"]),
                         (None, "marketa-svarcova-cultural-2025"))
        self.assertEqual(second["source"],
                         "https://platformy.soc.cas.cz/cs/aktuality/"
                         "platformova-prace-v-cr-zkusenosti-pracujicich-doporuceni-pro-praxi-policy-paper-syri")
        self.assertEqual(episodes[21441167]["creditSource"], "https://plus.rozhlas.cz/vertikala-9661144/2")
        for earlier, repeat in ((21441104, 21441147), (21441123, 21441151), (21441085, 21441202)):
            self.assertEqual(episodes[earlier]["source"], episodes[repeat]["source"])
            self.assertTrue(next(slot["repeat"] for slot in episodes[repeat]["slots"] if slot["id"] == repeat))
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})
