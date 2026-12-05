import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TextBatch20261203ExtensionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(
            (ROOT / "data/research/text-batches/2026-12-03.json").read_text()
        )
        cls.broadcasts = json.loads(
            (ROOT / "data/research/broadcasts/2026-12-03.json").read_text()
        )
        cls.by_show = {item["show"]: item for item in cls.broadcasts}

    def test_three_editions_cover_ten_schedule_terms_across_two_days(self):
        selected = [
            self.by_show["Jak to vidí..."],
            self.by_show["Hovory"],
            self.by_show["Názory a argumenty"],
        ]
        slots = [slot for item in selected for slot in item["slots"]]
        self.assertEqual(len(slots), 10)
        self.assertEqual(len({slot["id"] for slot in slots}), 10)
        self.assertEqual(sum(slot["repeat"] for slot in slots), 8)

    def test_guests_are_not_presenters_or_commentators(self):
        self.assertEqual(
            self.by_show["Jak to vidí..."]["guestCredits"],
            [{"name": "Lenka Hrabalová", "capacity": "arabistka a cestovatelka"}],
        )
        self.assertEqual(
            self.by_show["Hovory"]["guestCredits"],
            [{"name": "Filip Remunda", "capacity": "dokumentarista"}],
        )
        self.assertNotIn("guestCredits", self.by_show["Názory a argumenty"])
        credit = self.batch["credits"][
            "https://plus.rozhlas.cz/poslechnete-si-vsechny-ctvrtecni-komentare-s-kamilou-pesekovou-9660651"
        ]
        self.assertEqual(credit["presenter"], "Kamila Pešeková")
        self.assertEqual(credit["byline"], ["Kamila Pešeková"])

    def test_two_profiles_publish_missing_affiliation_and_image_rights(self):
        profiles = {
            item["id"]: item for item in self.batch["guestProfiles"]
            if item["id"] in {"lenka-hrabalova", "filip-remunda"}
        }
        self.assertEqual(set(profiles), {"lenka-hrabalova", "filip-remunda"})
        for profile in profiles.values():
            appearance = profile["appearances"][0]
            self.assertIsNone(appearance["institution"])
            self.assertIn("nepřebíráme", profile["portraitNote"]["text"])
            self.assertTrue(appearance["professionalSource"]["url"].startswith("https://"))

    def test_both_axes_are_documented_exclusions_not_neutral_scores(self):
        reviews = [
            item for item in self.batch["reviewedAppearances"]
            if item["person"] in {"Lenka Hrabalová", "Filip Remunda"}
        ]
        self.assertEqual(len(reviews), 4)
        self.assertEqual(
            {(item["person"], item["axis"]) for item in reviews},
            {
                ("Lenka Hrabalová", "economic"),
                ("Lenka Hrabalová", "cultural"),
                ("Filip Remunda", "economic"),
                ("Filip Remunda", "cultural"),
            },
        )
        self.assertTrue(all(item["status"] == "excluded" for item in reviews))
        self.assertTrue(all(item["assessment"] is None for item in reviews))
        self.assertTrue(all(item["reason"] and item["source"] and item["quote"] for item in reviews))


if __name__ == "__main__":
    unittest.main()
