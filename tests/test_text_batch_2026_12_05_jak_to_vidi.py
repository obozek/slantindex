import csv
import json
from pathlib import Path
import unittest

from slantindex.reviewed_contributions import reviewed_window


ROOT = Path(__file__).resolve().parents[1] / "data/research"


class JakToVidiDecemberBatchTests(unittest.TestCase):
    def test_programme_terms_are_reprises_and_credits_are_distinct(self):
        editions = json.loads((ROOT / "broadcasts/2026-12-02-jak-to-vidi.json").read_text())
        batch = json.loads((ROOT / "text-batches/2026-12-05-jak-to-vidi.json").read_text())
        expected_slots = {"Milan Pospíšil": [21440657, 21440712], "Vít Hradil": [21440770]}
        for edition in editions:
            guest, = edition["guestCredits"]
            self.assertEqual([slot["id"] for slot in edition["slots"]], expected_slots[guest["name"]])
            credits = batch["credits"][edition["creditSource"]]
            self.assertEqual(credits["guests"], [guest["name"]])
            self.assertNotIn(guest["name"], credits["presenters"])
            for slot in edition["slots"]:
                day = slot["start"][:10]
                with (ROOT / f"schedules/daily/{day}.csv").open() as source:
                    row, = [item for item in csv.DictReader(source) if int(item["id"]) == slot["id"]]
                self.assertEqual((row["title"], row["since"], row["till"], row["repetition"]),
                                 (edition["show"], slot["start"], slot["end"], "1"))
                self.assertTrue(slot["repeat"])
        self.assertIn("Vít Hradil", batch["credits"][editions[1]["creditSource"]]["byline"])

    def test_validated_reviews_preserve_owner_and_unscored_statuses(self):
        editions = json.loads((ROOT / "broadcasts/2026-12-02-jak-to-vidi.json").read_text())
        batch = json.loads((ROOT / "text-batches/2026-12-05-jak-to-vidi.json").read_text())
        bundle = reviewed_window(ROOT, None, editions, [], None, True)
        statuses = {(item["person"], item["axis"]): item["status"] for item in bundle["decisions"]}
        self.assertEqual(statuses, {
            ("Milan Pospíšil", "economic"): "relevant",
            ("Milan Pospíšil", "cultural"): "relevant",
            ("Vít Hradil", "economic"): "awaiting",
            ("Vít Hradil", "cultural"): "excluded",
        })
        reviews = bundle["assessments"]
        review = reviews["ceska-konference-rektoru-economic-insufficient-2026-08"]
        self.assertEqual((review["subject"], review["organization"], review["status"], review["score"]),
                         ("ceska-konference-rektoru", "Česká konference rektorů", "insufficient", None))
        cultural = reviews["ceska-konference-rektoru-cultural-civic-participation-2026"]
        self.assertEqual((cultural["subject"], cultural["organization"], cultural["status"], cultural["score"]),
                         ("ceska-konference-rektoru", "Česká konference rektorů", "scored", 1))
        milan, = [profile for profile in batch["guestProfiles"] if profile["id"] == "milan-pospisil"]
        appearance, = milan["appearances"]
        self.assertIn("Tato část je na kulturní ose relevantní", appearance["cultural"])
        self.assertIn("nikoli Milanu Pospíšilovi osobně", appearance["cultural"])
        self.assertTrue(all(not item["slots"] and "premiereSlot" not in item for item in bundle["decisions"]))
