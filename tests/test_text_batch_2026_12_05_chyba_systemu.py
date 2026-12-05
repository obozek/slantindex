import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = "https://plus.rozhlas.cz/koho-chleba-jis-toho-pisen-zpivej-kultura-a-umeni-maji-prinaset-konflikt-9659060"


class TextBatch20261205ChybaSystemuTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(
            (ROOT / "data/research/text-batches/2026-12-05.json").read_text()
        )
        cls.editions = []
        for day in ("2026-11-28", "2026-11-29", "2026-11-30"):
            broadcasts = json.loads(
                (ROOT / f"data/research/broadcasts/{day}.json").read_text()
            )
            cls.editions.extend(
                item for item in broadcasts if item.get("source") == SOURCE
            )

    def test_one_premiere_and_two_reprises_share_the_same_guest_credits(self):
        self.assertEqual(len(self.editions), 3)
        slots = [slot for item in self.editions for slot in item["slots"]]
        self.assertEqual({slot["id"] for slot in slots}, {21384061, 21384168, 21384219})
        self.assertEqual(sum(slot["repeat"] for slot in slots), 2)
        expected = [
            {"name": "Apolena Rychlíková", "capacity": "šéfredaktorka serveru Page Not Found"},
            {"name": "David Klimeš", "capacity": "komentátor"},
            {"name": "Jiří Ludvík", "capacity": "prezident Hudebního festivalu Znojmo"},
        ]
        self.assertTrue(all(item["guestCredits"] == expected for item in self.editions))
        self.assertTrue(all(item["creditSource"] == SOURCE for item in self.editions))

    def test_moderator_and_editor_are_not_guests(self):
        guests = {credit["name"] for credit in self.editions[0]["guestCredits"]}
        self.assertTrue({"Jan Pokorný", "Iva Vokurková"}.isdisjoint(guests))
        credits = self.batch["credits"][SOURCE]
        self.assertEqual(credits["presenters"], ["Jan Pokorný"])
        self.assertEqual(credits["editor"], "Iva Vokurková")

    def test_new_guest_and_institution_keep_score_ownership_explicit(self):
        profile = self.batch["guestProfiles"][0]
        self.assertEqual(profile["id"], "jiri-ludvik")
        self.assertEqual(profile["appearances"][0]["institution"], "hudebni-festival-znojmo")
        institution = self.batch["institutions"][0]
        self.assertEqual(institution["id"], "hudebni-festival-znojmo")
        assessments = {item["id"]: item for item in self.batch["assessments"]}
        cultural = assessments["hudebni-festival-znojmo-cultural-2026-11"]
        self.assertEqual(cultural["organization"], "Hudební festival Znojmo")
        self.assertEqual(cultural["subject"], institution["id"])
        self.assertEqual(cultural["revision"], 2)
        self.assertEqual(cultural["score"], 1)
        economic = assessments["hudebni-festival-znojmo-economic-insufficient-2026-11"]
        self.assertEqual(economic["status"], "insufficient")
        self.assertIsNone(economic["score"])

    def test_four_new_scores_are_evidenced_and_no_neutral_score_is_invented(self):
        scored = [item for item in self.batch["assessments"] if item["status"] == "scored"]
        self.assertEqual(len(scored), 4)
        self.assertEqual({item["score"] for item in scored}, {1})
        self.assertTrue(
            all(item["reason"] and item["counterevidence"] and item["evidence"]["quote"] for item in scored)
        )
        self.assertNotIn(0, {item["score"] for item in self.batch["assessments"] if item["score"] is not None})

    def test_all_six_axis_decisions_are_relevant_and_traceable(self):
        reviews = [
            item for item in self.batch["reviewedAppearances"]
            if item["source"] == SOURCE
        ]
        self.assertEqual(len(reviews), 6)
        self.assertTrue(all(item["status"] == "relevant" for item in reviews))
        self.assertTrue(all(item["assessment"] for item in reviews))
        self.assertTrue(all(item["reason"] and item["source"] and item["quote"] for item in reviews))
        self.assertEqual({item["participantCount"] for item in reviews}, {3})
        self.assertFalse(any(item["status"] == "excluded" for item in reviews))


if __name__ == "__main__":
    unittest.main()
