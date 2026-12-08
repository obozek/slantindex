from collections import Counter
from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from slantindex.broadcasts import observed_broadcasts

ROOT = Path(__file__).resolve().parents[1] / "data/research/broadcasts"


class ObservedBroadcastsTest(unittest.TestCase):
    def test_month_preserves_baseline_and_deduplicates_recordings(self):
        episodes = observed_broadcasts(ROOT, date(2026, 10, 29), date(2026, 11, 27))
        baseline = {"Interview Plus": 63, "Osobnost Plus": 80, "Pro a proti": 77}
        self.assertEqual(sum(ep["show"] in baseline for ep in episodes), 70)
        self.assertEqual(len({e["source"] for e in episodes}), len(episodes))
        slots = Counter(e["show"] for e in episodes for _ in e["slots"])
        self.assertEqual({name: slots[name] for name in baseline}, baseline)
        september = next(ep for ep in episodes if ep["date"] == "2026-09-30")
        self.assertTrue(all(s["repeat"] for s in september["slots"]))

    def test_partial_window_keeps_only_matching_schedule_dates(self):
        day = date(2026, 11, 2)
        episodes = observed_broadcasts(ROOT, day, day)
        interview = next(e for e in episodes if e["topic"] == "Předkupní právo k zemědělské půdě")
        self.assertEqual(interview["organizations"], ["Asociace soukromého zemědělství ČR"])
        self.assertEqual(len(interview["slots"]), 2)
        self.assertEqual({s["source"] for s in interview["slots"]},
                         {"https://api.rozhlas.cz/data/v2/schedule/day/2026/11/02/plus.json"})
        historic = observed_broadcasts(ROOT, date(2026, 9, 23), date(2026, 9, 23))
        self.assertEqual(len(historic), 2)
        budget = next(item for item in historic if item["show"] == "Dvacet minut Radiožurnálu")
        self.assertEqual((budget["date"], budget["listedGuestCount"],
                          budget["organizations"]),
                         ("2026-09-22", 1, ["Motoristé sobě"]))
        self.assertEqual([(slot["id"], slot["repeat"])
                          for slot in budget["slots"]], [(21258525, True)])
        personality = next(item for item in historic if item["show"] == "Osobnost Plus")
        self.assertEqual((personality["date"], personality["listedGuestCount"],
                          personality["organizations"]), ("2026-09-23", 1, []))
        self.assertEqual([(slot["id"], slot["repeat"])
                          for slot in personality["slots"]], [
            (21258572, False), (21258612, True),
        ])

    def test_rejects_double_counted_slots(self):
        record = json.loads(next(ROOT.glob("*.json")).read_text())[0]
        with TemporaryDirectory() as tmp:
            Path(tmp, "duplicate.json").write_text(json.dumps([record, record]))
            with self.assertRaisesRegex(ValueError, "slot ID"):
                observed_broadcasts(Path(tmp), date.min, date.max)

    def test_sourced_unnamed_guests_count_once_per_recording(self):
        day = date(2026, 12, 7)
        catalogue = ROOT / "2026-12-07-reparat-univerzity-tretiho-veku.json"
        original, = json.loads(catalogue.read_text())
        with TemporaryDirectory() as tmp:
            path = Path(tmp, "programme.json")
            path.write_text(json.dumps([original]))
            episode, = observed_broadcasts(Path(tmp), day, day)
            self.assertEqual(episode["listedGuestCount"], 3)
            self.assertNotIn("guestCredits", episode)
            self.assertNotIn("unnamedGuestCount", episode)
            self.assertEqual(episode["organizations"], [])
            self.assertEqual([(slot["id"], slot["repeat"]) for slot in episode["slots"]],
                             [(21441299, False), (21441328, True)])
            for record in ({**original, "unnamedGuestCount": True},
                           {**original, "unnamedGuestCount": -1},
                           {key: value for key, value in original.items() if key != "creditSource"}):
                with self.subTest(count=record["unnamedGuestCount"], source=record.get("creditSource")):
                    path.write_text(json.dumps([record]))
                    with self.assertRaisesRegex(ValueError, "unnamed guest credits"):
                        observed_broadcasts(Path(tmp), day, day)
