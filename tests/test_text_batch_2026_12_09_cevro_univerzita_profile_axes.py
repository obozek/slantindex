import hashlib
import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/research/text-batches/2026-12-09-cevro-univerzita-profile-axes.json"
CULTURAL_BATCH = ROOT / "data/research/text-batches/2026-12-05-dalsi-rozhovory.json"


class CevroUniverzitaProfileAxesBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(BATCH.read_text())
        cls.profile = cls.batch["institutions"][0]
        cls.economic = cls.batch["assessments"][0]
        cls.cultural = next(
            row for row in json.loads(CULTURAL_BATCH.read_text())["assessments"]
            if row["id"] == "cevro-univerzita-cultural-2026"
        )
        cls.text_batches = [
            json.loads(path.read_text())
            for path in (ROOT / "data/research/text-batches").glob("*.json")
        ]
        cls.images = {
            key: value
            for batch in cls.text_batches
            for key, value in batch.get("images", {}).items()
        }

    def test_profile_finishes_both_axes_and_limits_score_owner(self):
        self.assertEqual(self.profile["id"], "cevro-univerzita")
        notes = {note["axis"]: note for note in self.profile["axisNotes"]}
        self.assertEqual(set(notes), {"economic", "cultural"})
        self.assertIn("samotná afiliace zaměstnance nestačí", notes["economic"]["reason"])
        self.assertIn("není automaticky osobním skóre", notes["cultural"]["reason"])
        self.assertIn("Použijí se jen", self.profile["finding"])

    def test_economic_review_publishes_uncertainty_without_inventing_score(self):
        assessment = self.economic
        self.assertEqual(
            (assessment["subject"], assessment["organization"], assessment["axis"]),
            ("cevro-univerzita", "CEVRO Univerzita", "economic"),
        )
        self.assertEqual((assessment["status"], assessment["score"]),
                         ("insufficient", None))
        self.assertEqual((assessment["decision"], assessment["publishable"]),
                         ("approved", True))
        self.assertIn("nelze přidělit", assessment["reason"])
        self.assertIn("byl domněnkou", assessment["counterevidence"])
        digest = hashlib.sha256(json.dumps(
            assessment["evidence"], ensure_ascii=False, sort_keys=True,
            separators=(",", ":"),
        ).encode()).hexdigest()
        self.assertEqual(assessment["evidenceHash"], digest)

    def test_cultural_note_matches_existing_approved_score(self):
        note = next(row for row in self.profile["axisNotes"]
                    if row["axis"] == "cultural")
        self.assertEqual((self.cultural["status"], self.cultural["score"]),
                         ("scored", 1))
        self.assertEqual((self.cultural["decision"], self.cultural["publishable"]),
                         ("approved", True))
        self.assertEqual(self.cultural["evidence"]["url"], note["url"])

    def test_all_four_documented_people_remain_linked_without_becoming_spokespeople(self):
        direct = {
            row["id"]
            for batch in self.text_batches
            for row in batch.get("guestProfiles", []) + batch.get("guestProfilePatches", [])
            if any(appearance.get("institution") == "cevro-univerzita"
                   for appearance in row.get("appearances", []))
        }
        related = {
            row["id"]
            for batch in self.text_batches
            for row in batch.get("guestProfiles", []) + batch.get("guestProfilePatches", [])
            if any(appearance.get("otherAffiliation", {}).get("institution") ==
                   "cevro-univerzita" for appearance in row.get("appearances", []))
        }
        self.assertTrue({"jiri-sedivy-general", "ladislav-mrklas", "martina-heranova"}
                        .issubset(direct))
        self.assertIn("katerina-weissova", related)
        self.assertIn("samotná pracovní afiliace nestačí", self.profile["finding"])

    def test_profile_keeps_official_press_kit_logo_and_credit(self):
        image = self.images["cevro-univerzita"]
        self.assertEqual(image["source"], "https://www.cevro.cz/pro-media/")
        self.assertEqual(image["credit"], "CEVRO Univerzita")
        self.assertEqual(image["license"], "Logo z tiskové sady univerzity")
        self.assertTrue((ROOT / "site/public" / image["image"].lstrip("/")).is_file())


if __name__ == "__main__":
    unittest.main()
