import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TextBatch2026120203Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batches = [
            json.loads((ROOT / f"data/research/text-batches/{day}.json").read_text())
            for day in ("2026-12-02", "2026-12-03")
        ]
        cls.broadcasts = [
            item
            for day in ("2026-12-02", "2026-12-03")
            for item in json.loads(
                (ROOT / f"data/research/broadcasts/{day}.json").read_text()
            )
            if item["show"] not in {
                "Vinohradská 12", "Věda Plus", "Portréty",
                "Na Východ!", "Kniha dne", "Návraty časem", "Radiokniha",
            }
        ]

    def test_fourteen_editions_cover_forty_five_schedule_terms(self):
        new_sources = {item["source"] for item in self.broadcasts}
        self.assertEqual(len(new_sources), 14)
        slots = [
            slot
            for item in self.broadcasts
            if item["source"] in new_sources
            for slot in item["slots"]
        ]
        self.assertEqual(len(slots), 45)
        self.assertEqual(sum(slot["repeat"] for slot in slots), 32)
        budget_edition, = [item for item in self.broadcasts if item["show"] == "Řečí peněz"]
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in budget_edition["slots"]],
                         [(21440870, False), (21440920, True), (21441110, True), (21441137, True)])

    def test_guests_are_distinct_from_presenters(self):
        guests = {
            credit["name"] for item in self.broadcasts
            for credit in item.get("guestCredits", [])
        }
        self.assertEqual(
            guests,
            {
                "Benjamin Činčila", "Jana Murová", "Zuzana Pavelková",
                "Renáta Černá", "Alexandra Košťálová", "Petr Drbohlav",
                "Tomáš Sedláček", "Miroslav Singer", "Marie Zámečníková",
                "Jana Matesová", "Tomio Okamura", "Lenka Hrabalová",
                "Filip Remunda", "Tomáš Kulka",
            },
        )
        presenters = {
            item["presenter"]
            for batch in self.batches
            for item in batch.get("credits", {}).values()
        }
        self.assertTrue(guests.isdisjoint(presenters))

    def test_existing_guest_is_patched_and_thirteen_profiles_are_new(self):
        self.assertEqual(self.batches[0]["guestProfilePatches"][0]["id"], "jana-murova")
        profiles = {
            profile["id"] for batch in self.batches
            for profile in batch["guestProfiles"]
            if profile["id"] != "ivana-singr-trummova"
        }
        self.assertEqual(
            profiles,
            {
                "benjamin-cincila", "zuzana-pavelkova", "renata-cerna",
                "alexandra-kostalova", "petr-drbohlav", "tomas-sedlacek",
                "miroslav-singer", "marie-zamecnikova", "jana-matesova",
                "tomio-okamura", "lenka-hrabalova", "filip-remunda",
                "tomas-kulka",
            },
        )

    def test_opu_revision_preserves_old_interval_and_changes_owner_score(self):
        old = json.loads(
            (ROOT / "data/research/text-batches/2026-08-13.json").read_text()
        )
        old_score = next(
            item for item in old["assessments"]
            if item["id"] == "organizace-pro-pomoc-uprchlikum-cultural-2026-08"
        )
        new_score = self.batches[0]["assessments"][0]
        self.assertEqual((old_score["score"], old_score["until"]), (0, "2026-12-02"))
        self.assertEqual((new_score["subject"], new_score["score"]),
                         ("organizace-pro-pomoc-uprchlikum", 1))

    def test_neutral_topics_are_excluded_not_scored_zero(self):
        reviews = [
            item for batch in self.batches for item in batch["reviewedAppearances"]
            if item["person"] in {"Renáta Černá", "Alexandra Košťálová", "Petr Drbohlav"}
        ]
        self.assertEqual(len(reviews), 6)
        self.assertTrue(all(item["status"] == "excluded" for item in reviews))
        self.assertTrue(all(item["assessment"] is None for item in reviews))
        self.assertTrue(all(item.get("scopeSource") for item in reviews))

    def test_faculty_is_specific_and_scores_keep_their_owner(self):
        newest = self.batches[1]
        profile = next(
            item for item in newest["guestProfiles"]
            if item["id"] == "marie-zamecnikova"
        )
        self.assertEqual(
            profile["appearances"][0]["institution"],
            "katedra-ustavniho-prava-politologie-prf-mu",
        )
        assessments = {item["id"]: item for item in newest["assessments"]}
        self.assertEqual(
            (assessments["jana-matesova-economic-2026-12"]["subject"],
             assessments["jana-matesova-economic-2026-12"]["organization"],
             assessments["jana-matesova-economic-2026-12"]["score"]),
            ("jana-matesova", None, None),
        )
        reviews = [
            item for item in newest["reviewedAppearances"]
            if item["person"] == "Tomio Okamura"
        ]
        self.assertEqual(
            {item["axis"]: item["assessment"] for item in reviews},
            {
                "economic": "spd-economic-2025",
                "cultural": "tomio-okamura-cultural-2026-12",
            },
        )

    def test_alarm_extreme_scores_require_institutional_breadth_and_scale(self):
        batch = json.loads(
            (ROOT / "data/research/text-batches/2026-11-24.json").read_text()
        )
        assessments = {
            item["axis"]: item for item in batch["assessments"]
            if item["subject"] == "alarm"
        }
        self.assertEqual(
            {axis: (item["score"], item["revision"])
             for axis, item in assessments.items()},
            {"economic": (2, 3), "cultural": (2, 3)},
        )
        notes = batch["institutions"][0]["axisNotes"]
        self.assertEqual(sum(item["axis"] == "economic" for item in notes), 2)
        self.assertEqual(sum(item["axis"] == "cultural" for item in notes), 2)
        self.assertTrue(all(item["url"].startswith("https://denikalarm.cz/")
                            for item in notes))


if __name__ == "__main__":
    unittest.main()
