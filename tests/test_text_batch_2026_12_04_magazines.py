import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TextBatch20261204MagazinesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(
            (ROOT / "data/research/text-batches/2026-12-04.json").read_text()
        )
        cls.days = {
            day: json.loads(
                (ROOT / f"data/research/broadcasts/{day}.json").read_text()
            )
            for day in ("2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03")
        }

    def test_four_series_add_fifteen_program_terms(self):
        selected = [
            item
            for day in self.days.values()
            for item in day
            if item["show"] in {"Kniha dne", "Návraty časem", "Na Východ!", "Radiokniha"}
            and any(slot["id"] >= 21440610 for slot in item["slots"])
        ]
        slots = [slot for item in selected for slot in item["slots"] if slot["id"] >= 21440610]
        self.assertEqual(len(slots), 15)
        self.assertEqual(len({slot["id"] for slot in slots}), 15)
        self.assertEqual(sum(slot["repeat"] for slot in slots), 7)

    def test_guests_are_separate_from_authors_presenters_and_subjects(self):
        editions = [item for day in self.days.values() for item in day]
        guests = {
            credit["name"]
            for item in editions
            for credit in item.get("guestCredits", [])
            if item["date"] in {"2026-12-01", "2026-12-02"}
        }
        self.assertTrue(
            {"Michaela Fukačová", "Pavel Eichler", "Michal Miovský", "Kateřina Fuksová"}.issubset(guests)
        )
        self.assertTrue({"Michaela Vetešková", "Alžběta Havlová", "Josef Pazderka", "Ondřej Soukup"}.isdisjoint(guests))
        self.assertTrue({"Johannes Urzidil", "Ian Kershaw", "Otilie Vranská", "Ditta Kůtová"}.isdisjoint(guests))
        radiokniha = [item for item in editions if item["show"] == "Radiokniha"]
        self.assertTrue(all("guestCredits" not in item for item in radiokniha))

    def test_profiles_keep_faculties_and_clinic_specific(self):
        profiles = {profile["id"]: profile for profile in self.batch["guestProfiles"]}
        self.assertEqual(
            set(profiles),
            {"michaela-fukacova", "pavel-eichler", "michal-miovsky", "katerina-fuksova"},
        )
        self.assertEqual(
            profiles["katerina-fuksova"]["appearances"][0]["institution"],
            "fsv-uk",
        )
        self.assertEqual(
            profiles["michal-miovsky"]["appearances"][0]["institution"],
            "klinika-adiktologie-1-lf-uk-vfn",
        )
        institution_ids = {item["id"] for item in self.batch["institutions"]}
        self.assertEqual(institution_ids, {"fsv-uk", "klinika-adiktologie-1-lf-uk-vfn"})

    def test_only_documented_out_of_scope_contributions_are_excluded(self):
        reviews = self.batch["reviewedAppearances"]
        self.assertEqual(len(reviews), 6)
        self.assertTrue(all(item["status"] == "excluded" for item in reviews))
        self.assertTrue(all(item["assessment"] is None for item in reviews))
        self.assertTrue(all(item["reason"] and item["source"] and item["quote"] for item in reviews))
        self.assertNotIn("Kateřina Fuksová", {item["person"] for item in reviews})
        fuksova = next(item for item in self.batch["guestProfiles"] if item["id"] == "katerina-fuksova")
        self.assertIn("nedostatečný", fuksova["appearances"][0]["economic"])


if __name__ == "__main__":
    unittest.main()
