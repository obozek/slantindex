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
            if item["show"] in {"Pro a proti", "Interview Plus"}
        ]

    def test_four_editions_cover_twelve_schedule_terms(self):
        new_sources = {
            item["source"] for item in self.broadcasts
            if "titulky-me-vyplasily" not in item["source"]
        }
        self.assertEqual(len(new_sources), 4)
        slots = [
            slot
            for item in self.broadcasts
            if item["source"] in new_sources
            for slot in item["slots"]
        ]
        self.assertEqual(len(slots), 12)
        self.assertEqual(sum(slot["repeat"] for slot in slots), 8)

    def test_guests_are_distinct_from_presenters_and_authors(self):
        guests = {
            credit["name"] for item in self.broadcasts
            for credit in item["guestCredits"]
        }
        self.assertEqual(
            guests,
            {
                "Benjamin Činčila", "Jana Murová", "Zuzana Pavelková",
                "Renáta Černá", "Alexandra Košťálová", "Petr Drbohlav",
            },
        )
        credits = {
            name
            for batch in self.batches
            for item in batch.get("credits", {}).values()
            for name in [item["presenter"], *item["byline"]]
        }
        self.assertTrue(guests.isdisjoint(credits))

    def test_existing_guest_is_patched_and_seven_profiles_are_new(self):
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
                "miroslav-singer",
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


if __name__ == "__main__":
    unittest.main()
