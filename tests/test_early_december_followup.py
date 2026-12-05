import csv
import json
from pathlib import Path
import unittest

from slantindex.reviewed_contributions import reviewed_window


ROOT = Path(__file__).resolve().parents[1] / "data/research"


class EarlyDecemberFollowupTests(unittest.TestCase):
    def test_december_repeats_keep_the_original_edition(self):
        catalogue = {
            slot["id"]: (edition, slot)
            for file in ("2026-11-30.json", "2026-12-01.json", "2026-12-01-dalsi-rozhovory.json")
            for edition in json.loads((ROOT / "broadcasts" / file).read_text())
            for slot in edition["slots"]
        }
        for repeat_id, baseline_id in ((21440598, 21384264), (21440722, 21440636),
                                       (21440726, 21440648), (21440714, 21440642),
                                       (21440708, 21440680), (21440691, 21440666)):
            edition, repeat = catalogue[repeat_id]
            self.assertIs(edition, catalogue[baseline_id][0])
            self.assertTrue(repeat["repeat"])
            day = repeat["start"][:10]
            with (ROOT / f"schedules/daily/{day}.csv").open() as source:
                row, = (r for r in csv.DictReader(source) if int(r["id"]) == repeat_id)
            self.assertEqual((row["title"], row["since"], row["till"], row["repetition"]),
                             (edition["show"], repeat["start"], repeat["end"], "1"))

    def test_expertise_and_affiliation_do_not_apply_the_university_score(self):
        editions = json.loads((ROOT / "broadcasts/2026-12-01-dalsi-rozhovory.json").read_text())
        bundle = reviewed_window(ROOT, None, editions, [], None, True)
        self.assertEqual(bundle["assessments"], {})
        self.assertEqual({(d["person"], d["axis"], d["status"]) for d in bundle["decisions"]}, {
            ("Jiří Šedivý", "economic", "awaiting"), ("Jiří Šedivý", "cultural", "excluded"),
            ("David Kraus", "economic", "excluded"), ("David Kraus", "cultural", "excluded"),
        })
        self.assertTrue(all(d["organization"] is None and d["assessment"] is None and not d["slots"]
                            for d in bundle["decisions"]))
