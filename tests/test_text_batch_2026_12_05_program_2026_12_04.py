import csv
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
DATE = "2026-12-04"
GUESTS = {
    "Kristina Roháčková",
    "Jakub Červinka",
    "Irena Kalhousová",
    "Eva Hladíková",
    "Lubomír Hladík",
    "Petr Koubský",
    "Kateřina Chauveau",
    "Zdeněk Zajíček",
}
NEW_PROFILE_IDS = {
    "kristina-rohackova",
    "jakub-cervinka",
    "irena-kalhousova",
    "eva-hladikova",
    "lubomir-hladik",
    "katerina-chauveau",
    "zdenek-zajicek",
}


class TextBatch20261205Program20261204Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(
            (ROOT / "data/research/text-batches/2026-12-05.json").read_text()
        )
        cls.broadcasts = json.loads(
            (ROOT / "data/research/broadcasts/2026-12-04.json").read_text()
        )
        with (ROOT / "data/research/schedules/daily/2026-12-04.csv").open(
            newline=""
        ) as handle:
            cls.schedule = list(csv.DictReader(handle))

    def test_six_editions_cover_ten_certain_program_terms_and_five_reprises(self):
        self.assertEqual(len(self.broadcasts), 6)
        slots = [slot for item in self.broadcasts for slot in item["slots"]]
        self.assertEqual(len(slots), 10)
        self.assertEqual(sum(slot["repeat"] for slot in slots), 5)
        self.assertEqual(len({slot["id"] for slot in slots}), 10)
        schedule_ids = {int(row["id"]) for row in self.schedule}
        self.assertTrue({slot["id"] for slot in slots}.issubset(schedule_ids))
        ranní = next(item for item in self.broadcasts if item["show"] == "Ranní Plus")
        self.assertEqual(ranní["slots"], [])
        zajicek = next(
            item for item in self.batch["guestProfiles"]
            if item["id"] == "zdenek-zajicek"
        )
        self.assertTrue(zajicek["appearances"][0]["exactSlotUnknown"])

    def test_guests_are_separate_from_presenters_and_authors(self):
        guests = {
            credit["name"]
            for item in self.broadcasts
            for credit in item["guestCredits"]
        }
        self.assertEqual(guests, GUESTS)
        source_urls = {item["creditSource"] for item in self.broadcasts}
        editorial = {
            name
            for url, credits in self.batch["credits"].items()
            if url in source_urls
            for name in [*credits["presenters"], *credits["byline"]]
        }
        self.assertTrue(guests.isdisjoint(editorial))

    def test_new_profiles_patch_and_exact_institution_are_public(self):
        profile_ids = {item["id"] for item in self.batch["guestProfiles"]}
        patch_ids = {item["id"] for item in self.batch["guestProfilePatches"]}
        self.assertTrue(NEW_PROFILE_IDS.issubset(profile_ids))
        self.assertIn("petr-koubsky", patch_ids)
        institutions = {item["id"] for item in self.batch["institutions"]}
        self.assertIn("herzlovo-centrum-izraelskych-studii", institutions)
        self.assertIn("bwindi-orphans", institutions)
        affiliation = next(
            item for item in self.batch["affiliations"]
            if item["guest"] == "irena-kalhousova"
        )
        self.assertEqual(
            affiliation["institution"],
            "herzlovo-centrum-izraelskych-studii",
        )
        self.assertFalse(any(
            item["guest"] in {"eva-hladikova", "lubomir-hladik"}
            for item in self.batch["affiliations"]
        ))
        affiliations = {
            item["guest"]: item["institution"]
            for item in self.batch["affiliations"]
        }
        self.assertEqual(affiliations["katerina-chauveau"], "bwindi-orphans")
        self.assertEqual(affiliations["zdenek-zajicek"], "hospodarska-komora-cr")

    def test_sixteen_axis_decisions_distinguish_relevance_and_exclusion(self):
        reviews = [
            item for item in self.batch["reviewedAppearances"]
            if item["date"] == DATE
        ]
        self.assertEqual(len(reviews), 16)
        self.assertEqual({item["person"] for item in reviews}, GUESTS)
        self.assertEqual({item["axis"] for item in reviews}, {"economic", "cultural"})
        relevant = [item for item in reviews if item["status"] == "relevant"]
        excluded = [item for item in reviews if item["status"] == "excluded"]
        self.assertEqual(len(relevant), 1)
        self.assertEqual(len(excluded), 15)
        self.assertEqual(relevant[0]["subject"], "hospodarska-komora-cr")
        self.assertEqual(relevant[0]["axis"], "cultural")
        self.assertEqual(
            relevant[0]["assessment"],
            "hospodarska-komora-cultural-2026-12",
        )
        self.assertTrue(all(item["assessment"] is None for item in excluded))
        self.assertTrue(all(
            item["reason"] and item["source"] and item["quote"]
            and item["author"] and item["date"]
            for item in reviews
        ))
        assessment = next(
            item for item in self.batch["assessments"]
            if item["id"] == "hospodarska-komora-cultural-2026-12"
        )
        self.assertEqual(assessment["score"], 1)
        self.assertEqual(assessment["organization"], "Hospodářská komora ČR")
        self.assertFalse(any(item.get("score") == 0 for item in self.batch["assessments"]))

    def test_multi_guest_editions_use_equal_share_but_single_guest_editions_do_not(self):
        reviews = [
            item for item in self.batch["reviewedAppearances"]
            if item["date"] == DATE
        ]
        multi = [
            item for item in reviews
            if item["person"] in {
                "Kristina Roháčková", "Jakub Červinka",
                "Eva Hladíková", "Lubomír Hladík",
            }
        ]
        single = [item for item in reviews if item not in multi]
        self.assertTrue(all(
            item["creditMethod"] == "equal-share"
            and item["participantCount"] == 2
            for item in multi
        ))
        self.assertTrue(all(
            "creditMethod" not in item and "participantCount" not in item
            for item in single
        ))

    def test_images_are_verified_but_not_copied_without_transfer_rights(self):
        profiles = {
            item["id"]: item for item in self.batch["guestProfiles"]
        }
        for profile_id in ("katerina-chauveau", "zdenek-zajicek"):
            note = profiles[profile_id]["portraitNote"]
            self.assertIn("nekopírujeme", note["text"])
            self.assertTrue(note["url"].startswith("https://"))
        institution = next(
            item for item in self.batch["institutions"]
            if item["id"] == "bwindi-orphans"
        )
        self.assertIn("licenci", institution["finding"])

    def test_complete_december_third_schedule_is_archived(self):
        with (ROOT / "data/research/schedules/daily/2026-12-03.csv").open(
            newline=""
        ) as handle:
            schedule = list(csv.DictReader(handle))
        self.assertEqual(len(schedule), 88)
        archive = json.loads((ROOT / "data/archive/2026-12.json").read_text())
        self.assertEqual(archive["2026-12-03"]["counts"][0], 88)


if __name__ == "__main__":
    unittest.main()
