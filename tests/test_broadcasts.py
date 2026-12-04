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
        self.assertFalse(observed_broadcasts(ROOT, date(2026, 9, 30), date(2026, 9, 30)))

    def test_rejects_double_counted_slots(self):
        # Pick a record that references no side files, so the duplicate check runs first.
        record = next(r for path in sorted(ROOT.glob("*.json")) for r in json.loads(path.read_text())
                      if "clipCreditFile" not in r and not any("interviewCueFile" in s for s in r["slots"]))
        with TemporaryDirectory() as tmp:
            Path(tmp, "duplicate.json").write_text(json.dumps([record, record]))
            with self.assertRaisesRegex(ValueError, "slot ID"):
                observed_broadcasts(Path(tmp), date.min, date.max)
