import hashlib
import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/research/text-batches/2026-12-10-seznam-zpravy-profile-axes.json"


class SeznamZpravyProfileAxesBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(BATCH.read_text())
        cls.profile = cls.batch["institutions"][0]
        cls.assessments = {row["id"]: row for row in cls.batch["assessments"]}
        cls.lucie = cls.batch["guestProfiles"][0]

    def test_institution_profile_covers_both_axes_without_inventing_scores(self):
        self.assertEqual(self.profile["id"], "seznam-zpravy")
        self.assertEqual({note["axis"] for note in self.profile["axisNotes"]}, {"economic", "cultural"})
        institution = [row for row in self.assessments.values() if row["subject"] == "seznam-zpravy"]
        self.assertEqual({row["axis"] for row in institution}, {"economic", "cultural"})
        for assessment in institution:
            self.assertEqual((assessment["status"], assessment["score"]), ("insufficient", None))
            self.assertEqual((assessment["decision"], assessment["publishable"]), ("approved", True))

    def test_new_lucie_profile_has_documented_role_affiliation_and_repeats(self):
        self.assertEqual((self.lucie["id"], self.lucie["name"]), ("lucie-stuchlikova", "Lucie Stuchlíková"))
        appearance = self.lucie["appearances"][0]
        self.assertEqual(appearance["institution"], "seznam-zpravy")
        self.assertEqual(appearance["show"], "Osobnost Plus")
        self.assertIn("nevystupovala jako mluvčí", appearance["roleNote"])
        self.assertIn("dvě reprízy", appearance["roleNote"])
        self.assertIn("Barbora Tachecí byla moderátorka", appearance["roleNote"])

    def test_lucie_reviews_are_completed_but_unscored_and_linked(self):
        personal = [row for row in self.assessments.values() if row["subject"] == "lucie-stuchlikova"]
        self.assertEqual({row["axis"] for row in personal}, {"economic", "cultural"})
        for assessment in personal:
            self.assertEqual((assessment["status"], assessment["score"]), ("insufficient", None))
            self.assertEqual((assessment["decision"], assessment["publishable"]), ("approved", True))
            self.assertIsNone(assessment["organization"])
            self.assertIn("ani k 0", assessment["reason"])
        decisions = self.batch["reviewedAppearances"]
        self.assertEqual({row["axis"] for row in decisions}, {"economic", "cultural"})
        self.assertTrue(all(row["status"] == "relevant" for row in decisions))
        self.assertEqual({row["assessment"] for row in decisions}, {row["id"] for row in personal})

    def test_person_and_institution_positions_stay_separate(self):
        self.assertIn("nepřenášejí", self.profile["finding"])
        self.assertIn("pracovní příslušnost je kontext", self.profile["finding"])
        for row in self.batch["reviewedAppearances"]:
            self.assertIsNone(row["organization"])

    def test_all_documented_people_get_current_official_sources(self):
        expected = {"lucie-stuchlikova", "lukas-valasek", "jindrich-sidlo", "filip-harzer", "martin-novak"}
        self.assertEqual({row["subject"] for row in self.batch["profileSources"]}, expected)
        self.assertEqual({row["id"] for row in self.batch["guestProfilePatches"]}, expected - {"lucie-stuchlikova"})
        self.assertTrue(all("seznamzpravy.cz/autor/" in row["url"] for row in self.batch["profileSources"]))

    def test_evidence_hashes_are_reproducible(self):
        for assessment in self.assessments.values():
            digest = hashlib.sha256(json.dumps(
                assessment["evidence"], ensure_ascii=False, sort_keys=True,
                separators=(",", ":"),
            ).encode()).hexdigest()
            self.assertEqual(assessment["evidenceHash"], digest)

    def test_licensed_lucie_portrait_is_public_and_attributed(self):
        portrait = self.batch["images"]["lucie-stuchlikova"]
        self.assertEqual(portrait["license"], "CC0 1.0")
        self.assertEqual(portrait["credit"], "IchheisseJJ · 2025")
        self.assertTrue((ROOT / "site/public" / portrait["image"].lstrip("/")).exists())
        self.assertIn("commons.wikimedia.org/wiki/File:", portrait["source"])

    def test_unlicensed_logo_is_not_copied(self):
        self.assertNotIn("seznam-zpravy", self.batch["images"])
        self.assertIn("souhlas", self.profile["finding"])
        self.assertEqual(self.profile["logoRules"], "https://o-seznam.cz/ke-stazeni/loga/")

    def test_batch_does_not_exclude_any_contribution(self):
        self.assertTrue(all(row["status"] != "excluded" for row in self.batch["reviewedAppearances"]))
        self.assertNotIn("exclusions", self.batch)


if __name__ == "__main__":
    unittest.main()
