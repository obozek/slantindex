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

    def test_four_series_add_sixteen_program_terms(self):
        selected = [
            item
            for day in self.days.values()
            for item in day
            if item["show"] in {"Kniha dne", "Návraty časem", "Na Východ!", "Radiokniha"}
            and any(slot["id"] >= 21440610 for slot in item["slots"])
        ]
        slots = [slot for item in selected for slot in item["slots"]
                 if slot["id"] >= 21440610 and slot["start"][:10] <= "2026-12-04"]
        self.assertEqual(len(slots), 16)
        self.assertEqual(len({slot["id"] for slot in slots}), 16)
        self.assertEqual(sum(slot["repeat"] for slot in slots), 8)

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

    def test_fuksova_repeat_preserves_the_original_and_unresolved_relevance(self):
        episode, = (item for item in self.days["2026-12-02"] if item["show"] == "Na Východ!")
        self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                         [(21440758, False), (21440807, True), (21440831, True), (21441226, True)])
        self.assertEqual(len({slot["programmeQuote"] for slot in episode["slots"]}), 1)
        later = json.loads(
            (ROOT / "data/research/text-batches/2026-12-08-fuksova-a-sikela.json").read_text()
        )
        reviews = [row for row in later["reviewedAppearances"] if row["subject"] == "katerina-fuksova"]
        self.assertCountEqual([(row["axis"], row["status"], row["assessment"]) for row in reviews],
                              [("economic", "awaiting", None), ("cultural", "awaiting", None)])
        self.assertTrue(all(row["edition"] == episode["source"] and row["date"] == episode["date"]
                            and row["scopeSource"] != row["source"] for row in reviews))


if __name__ == "__main__":
    unittest.main()
