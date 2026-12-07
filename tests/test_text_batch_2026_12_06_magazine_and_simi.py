from datetime import date
import unittest

from scripts.verify_release import verify
from test_public_verification import edition


class DecemberMagazineAndSimiTest(unittest.TestCase):
    def test_exact_magazine_and_reading_editions_do_not_add_guests(self):
        data = edition("observed", end=date(2026, 12, 6))
        by_slot = {slot["id"]: ep for ep in data["broadcasts"] for slot in ep["slots"]}
        magazine, debate, book = (by_slot[id_] for id_ in (21441165, 21441167, 21441223))
        self.assertTrue(magazine["source"].endswith("9661144/1"))
        self.assertNotIn("listedGuestCount", magazine)
        self.assertTrue(debate["source"].endswith("9661144/2"))
        self.assertEqual(debate["listedGuestCount"], 2)
        self.assertTrue(book["source"].endswith("9659017/5"))
        self.assertEqual(book["listedGuestCount"], 0)
        self.assertTrue(all(ep["organizations"] == [] for ep in (magazine, debate, book)))
        decisions = data["textReviews"]["decisions"]
        self.assertFalse(any(row["recording"] == magazine["source"] for row in decisions))
        exclusions = [row for row in decisions if row["recording"] == debate["source"]]
        self.assertCountEqual(
            [(row["person"], row["axis"]) for row in exclusions],
            [(guest, axis) for guest in ("Ráchel Bícová", "Josef Prokeš")
             for axis in ("economic", "cultural")],
        )
        for row in exclusions:
            self.assertEqual((row["status"], row["assessment"], row["slots"]), ("excluded", None, []))
            self.assertEqual(row["scopeSource"], debate["source"])
            correction, = row["corrections"]
            self.assertEqual((correction["fromStatus"], correction["toStatus"]), ("awaiting", "excluded"))
            self.assertEqual(correction["source"], debate["source"])

    def test_simi_insufficient_assessment_has_an_auditable_appearance_revision(self):
        data = edition("observed", end=date(2026, 12, 6))
        reviews = data["textReviews"]
        economic = next(row for row in reviews["decisions"] if row["person"] == "Magda Faltová"
                        and row["date"] == "2026-12-04" and row["axis"] == "economic")
        assessment = reviews["assessments"][economic["assessment"]]
        self.assertEqual((assessment["organization"], assessment["status"], assessment["score"]),
                         ("Sdružení pro integraci a migraci", "insufficient", None))
        self.assertEqual(economic["status"], "relevant")
        self.assertEqual(economic["slots"], [])
        correction, = economic["corrections"]
        self.assertIsNone(correction["fromAssessment"])
        self.assertEqual(correction["toAssessment"], assessment["id"])
        self.assertEqual(correction["source"], assessment["evidence"]["url"])
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})
