import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TextBatch20261202ReprisesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(
            (ROOT / "data/research/text-batches/2026-12-02.json").read_text()
        )
        cls.broadcasts = json.loads(
            (ROOT / "data/research/broadcasts/2026-12-02.json").read_text()
        )
        cls.by_show = {item["show"]: item for item in cls.broadcasts}

    def test_hovory_and_commentary_cover_seven_terms_across_two_days(self):
        editions = [self.by_show["Hovory"], self.by_show["Názory a argumenty"]]
        slots = [slot for item in editions for slot in item["slots"]]
        self.assertEqual(len(slots), 7)
        self.assertEqual(len({slot["id"] for slot in slots}), 7)
        self.assertEqual(sum(slot["repeat"] for slot in slots), 5)
        self.assertEqual(
            {slot["id"] for slot in slots if slot["start"].startswith("2026-12-03")},
            {21440827, 21440829, 21440838},
        )

    def test_presenter_and_commentary_author_are_not_guests(self):
        self.assertEqual(
            self.by_show["Hovory"]["guestCredits"],
            [{
                "name": "Tomáš Kulka",
                "capacity": (
                    "filozof a pedagog z Katedry estetiky Filozofické fakulty "
                    "Univerzity Karlovy"
                ),
            }],
        )
        self.assertNotIn("guestCredits", self.by_show["Názory a argumenty"])
        commentary = self.batch["credits"][
            "https://plus.rozhlas.cz/poslechnete-si-vsechny-stredecni-komentare-s-ondrejem-konradem-9660413"
        ]
        self.assertEqual(commentary["presenter"], "Ondřej Konrád")
        self.assertEqual(commentary["byline"], ["Ondřej Konrád"])

    def test_faculty_is_distinct_public_institution_with_official_logo(self):
        profile = next(
            item for item in self.batch["guestProfiles"]
            if item["id"] == "tomas-kulka"
        )
        appearance = profile["appearances"][0]
        self.assertEqual(
            appearance["institution"],
            "filozoficka-fakulta-univerzity-karlovy",
        )
        institutions = {item["id"]: item for item in self.batch["institutions"]}
        faculty = institutions["filozoficka-fakulta-univerzity-karlovy"]
        self.assertEqual(faculty["name"], "Filozofická fakulta Univerzity Karlovy")
        image = self.batch["images"]["filozoficka-fakulta-univerzity-karlovy"]
        self.assertEqual(
            image["image"],
            "/profily/filozoficka-fakulta-univerzity-karlovy.png",
        )
        self.assertTrue(
            (ROOT / "site/public" / image["image"].lstrip("/")).is_file()
        )

    def test_both_axes_are_documented_exclusions_not_zero_scores(self):
        reviews = [
            item for item in self.batch["reviewedAppearances"]
            if item["person"] == "Tomáš Kulka"
        ]
        self.assertEqual({item["axis"] for item in reviews}, {"economic", "cultural"})
        self.assertTrue(all(item["status"] == "excluded" for item in reviews))
        self.assertTrue(all(item["assessment"] is None for item in reviews))
        self.assertTrue(all(item["reason"] and item["source"] for item in reviews))


if __name__ == "__main__":
    unittest.main()
