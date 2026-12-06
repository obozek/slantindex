import csv
from fractions import Fraction
import json
from pathlib import Path
import unittest

from slantindex.reviewed_contributions import reviewed_window
from slantindex.text_batches import text_batches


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
    "Ondřej Stratilík",
}
NEW_PROFILE_IDS = {
    "kristina-rohackova",
    "jakub-cervinka",
    "irena-kalhousova",
    "eva-hladikova",
    "lubomir-hladik",
    "katerina-chauveau",
    "zdenek-zajicek",
    "ondrej-stratilik",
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

    def test_twelve_editions_cover_eighteen_program_terms_and_eight_reprises(self):
        self.assertEqual(len(self.broadcasts), 12)
        slots = [slot for item in self.broadcasts for slot in item["slots"] if slot["start"][:10] == DATE]
        self.assertEqual(len(slots), 18)
        self.assertEqual(sum(slot["repeat"] for slot in slots), 8)
        self.assertEqual(len({slot["id"] for slot in slots}), 18)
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
            for credit in item.get("guestCredits", [])
        }
        self.assertEqual(guests, GUESTS | {"Jan Sobotka", "Lenka Víchová"})
        source_urls = {item["creditSource"] for item in self.broadcasts}
        editorial = {
            name
            for url, credits in self.batch["credits"].items()
            if url in source_urls
            for name in [*credits.get("presenters", []), credits.get("presenter"), *credits.get("byline", []), credits.get("textBy")]
            if name
        }
        self.assertTrue(guests.isdisjoint(editorial))

    def test_supplement_pairs_exact_terms_and_separates_credit_roles(self):
        supplement, = [
            batch for batch in text_batches(ROOT / "data/research")
            if "jan-sobotka" in batch.get("images", {})
        ]
        credits = supplement["credits"]
        added = {item["show"]: item for item in self.broadcasts if item["creditSource"] in credits}
        self.assertEqual({show: (item["slots"][0]["id"], item["slots"][0]["repeat"])
                          for show, item in added.items()},
                         {"Jak to vidí...": (21440995, True),
                          "Kniha dne": (21441014, False),
                          "Dvacet minut Radiožurnálu": (21441018, False),
                          "Archiv Plus": (21441031, False)})
        authors_only = [added[show] for show in ("Kniha dne", "Archiv Plus")]
        self.assertTrue(all("guestCredits" not in edition for edition in authors_only))
        vichova = credits[added["Jak to vidí..."]["creditSource"]]
        self.assertEqual(vichova["guests"], ["Lenka Víchová"])
        self.assertEqual(vichova["presenters"], ["Zita Senková"])
        self.assertIn("Lenka Víchová", vichova["byline"])
        self.assertEqual(added["Dvacet minut Radiožurnálu"]["organizations"], [])
        self.assertEqual({(d["subject"], d["axis"], d["status"], d["assessment"])
                          for d in supplement["reviewedAppearances"]},
                         {("jan-sobotka", "economic", "awaiting", None),
                          ("jan-sobotka", "cultural", "awaiting", None),
                          ("lenka-vichova", "economic", "awaiting", None),
                          ("lenka-vichova", "cultural", "excluded", None)})
        for guest_id, image in supplement["images"].items():
            self.assertTrue(image["license"].startswith("CC BY"))
            self.assertTrue((ROOT / "site/public/profily" / f"{guest_id}.webp").is_file())

    def test_new_profiles_patch_and_exact_institution_are_public(self):
        profile_ids = {item["id"] for item in self.batch["guestProfiles"]}
        patch_ids = {item["id"] for item in self.batch["guestProfilePatches"]}
        self.assertTrue(NEW_PROFILE_IDS.issubset(profile_ids))
        self.assertIn("petr-koubsky", patch_ids)
        institutions = {item["id"] for item in self.batch["institutions"]}
        self.assertIn("herzlovo-centrum-izraelskych-studii", institutions)
        self.assertIn("bwindi-orphans", institutions)
        self.assertIn("aktualne-cz", institutions)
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
        self.assertEqual(affiliations["ondrej-stratilik"], "aktualne-cz")

    def test_eighteen_axis_decisions_distinguish_relevance_and_exclusion(self):
        reviews = [
            item for item in self.batch["reviewedAppearances"]
            if item["date"] == DATE
        ]
        self.assertEqual(len(reviews), 18)
        self.assertEqual({item["person"] for item in reviews}, GUESTS)
        self.assertEqual({item["axis"] for item in reviews}, {"economic", "cultural"})
        relevant = [item for item in reviews if item["status"] == "relevant"]
        excluded = [item for item in reviews if item["status"] == "excluded"]
        self.assertEqual(len(relevant), 2)
        self.assertEqual(len(excluded), 15)
        pending, = [item for item in reviews if item["status"] == "awaiting"]
        self.assertEqual((pending["person"], pending["axis"], pending["assessment"]),
                         ("Irena Kalhousová", "cultural", None))
        relevant_pairs = {
            (item["subject"], item["axis"], item["assessment"])
            for item in relevant
        }
        self.assertIn(
            ("hospodarska-komora-cr", "cultural", "hospodarska-komora-cultural-2026-12"),
            relevant_pairs,
        )
        self.assertIn(
            ("ondrej-stratilik", "economic", "ondrej-stratilik-economic-insufficient-2026-12"),
            relevant_pairs,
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
        insufficient = next(
            item for item in self.batch["assessments"]
            if item["id"] == "ondrej-stratilik-economic-insufficient-2026-12"
        )
        self.assertEqual(insufficient["status"], "insufficient")
        self.assertIsNone(insufficient["score"])
        self.assertIsNone(insufficient["organization"])
        self.assertFalse(any(item.get("score") == 0 for item in self.batch["assessments"]))

    def test_text_source_resolves_to_the_same_edition_for_public_arithmetic(self):
        episode = next(item for item in self.broadcasts if item["show"] == "Interview Plus")
        self.assertNotEqual(episode["source"], episode["creditSource"])
        axes = ("economic", "cultural")
        audit = {"minutes": 100, "approved": {axis: {} for axis in axes}}
        summary = {"axes": {axis: {} for axis in axes}}
        # Synthetic weights isolate the join and the relevance rules.
        episode = {**episode, "slots": [slot for slot in episode["slots"] if slot["start"][:10] == DATE]}
        timings = [dict(recording=episode["source"], slotId=slot["id"],
                        externalGuests=1, minutes=minutes)
                   for slot, minutes in zip(episode["slots"], (10, 20), strict=True)]
        reviewed_window(ROOT / "data/research", audit, [episode], timings, summary, True)
        self.assertEqual(len(audit["decisions"]), 2)
        for decision in audit["decisions"]:
            self.assertEqual(decision["recording"], episode["source"])
            self.assertEqual(decision["source"], episode["creditSource"])
            self.assertEqual(decision["slots"], [slot["id"] for slot in episode["slots"]])
        economic = summary["axes"]["economic"]["time"]
        cultural = summary["axes"]["cultural"]["time"]
        self.assertEqual((economic["eligible"], economic["excluded"]), (4200, 1800))
        self.assertEqual((cultural["eligible"], cultural["excluded"]), (6000, 0))
        self.assertEqual(cultural["missing"]["awaiting"], Fraction(1800))
        self.assertIsNone(cultural["index"])

        collision = dict(episode, source=episode["source"] + "-other")
        with self.assertRaisesRegex(ValueError, "Ambiguous edition evidence"):
            reviewed_window(ROOT / "data/research", audit, [episode, collision], timings, summary, True)

    def test_new_roles_and_reprise_are_textually_traceable(self):
        by_show = {item["show"]: item for item in self.broadcasts}
        vinohradska = by_show["Vinohradská 12"]
        self.assertEqual([slot["repeat"] for slot in vinohradska["slots"]], [False, True, True])
        self.assertEqual([slot["id"] for slot in vinohradska["slots"]], [21440977, 21441027, 21441046])
        source = vinohradska["creditSource"]
        credits = self.batch["credits"][source]
        self.assertEqual(credits["presenters"], ["Matěj Skalický"])
        self.assertEqual(credits["guests"], ["Ondřej Stratilík"])
        self.assertEqual(credits["editor"], "Kristýna Vašíčková")
        self.assertEqual(credits["research"], "Miroslav Tomek")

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
