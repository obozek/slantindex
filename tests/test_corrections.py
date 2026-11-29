from contextlib import closing
from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import unittest

from slantindex.archive import connect, import_day, snapshot
from slantindex.corrections import decide
from slantindex.demo import demo_pack
from slantindex.editorial import catalog, import_pack

ITEM = dict(id="synthetic-ticket", target="/archiv/", release="2026-11-27")


class CorrectionTests(unittest.TestCase):
    def test_start_day_determines_correction_when_carryover_disagrees(self):
        first, following = date(2026, 11, 22), date(2026, 11, 23)
        body = Path("tests/fixtures/2026-11-22.json").read_bytes()
        carryover = dict(json.loads(body)["data"][-1], repetition=False)
        with closing(connect(":memory:")) as db:
            import_day(db, first, body, "fixture:start")
            import_day(db, following, json.dumps({"data": [carryover]}).encode(), "fixture:following")
            change = dict(source_id=carryover["id"], repeat=False, previousRepeat=True, source="https://example.org/")
            with self.assertRaisesRegex(ValueError, "Stale"):
                decide(db, ITEM, "accepted", "Outdated", dict(change, previousRepeat=False))
            decide(db, ITEM, "accepted", "Checked start of broadcast", change)
            import_day(db, first, body, "fixture:start")
            days = snapshot(db, first, following)["days"]
            self.assertEqual([row["repeatSlots"] for row in days], [0, 0])
            self.assertEqual([row["coveredSeconds"] for row in days], [2700, 300])

    def test_retry_and_stale_changes(self):
        with closing(connect(":memory:")) as db:
            day = date(2026, 11, 22)
            body = Path("tests/fixtures/2026-11-22.json").read_bytes()
            import_day(db, day, body, "fixture:2026-11-22")
            row = db.execute("SELECT * FROM reviewed_broadcast WHERE repeat=0 LIMIT 1").fetchone()
            change = dict(source_id=row["source_id"], repeat=True, previousRepeat=False, source="https://example.org/")
            decide(db, ITEM, "accepted", "Fixture review", change)
            decide(db, ITEM, "accepted", "Fixture review", change)
            with self.assertRaisesRegex(ValueError, "Conflicting"):
                decide(db, ITEM, "accepted", "Fixture review", dict(change, repeat=False))
            with self.assertRaisesRegex(ValueError, "Stale"):
                decide(db, dict(ITEM, id="later"), "accepted", "Stale view", change)
            self.assertEqual(db.execute("SELECT count(*) FROM correction_decision").fetchone()[0], 1)
            import_day(db, day, body, "fixture:2026-11-22")
            self.assertTrue(db.execute("SELECT repeat FROM reviewed_broadcast WHERE source_id=?", (row["source_id"],)).fetchone()[0])

    def test_change_in_representation_is_effective_on_recording(self):
        with closing(connect(":memory:")) as db:
            pack = demo_pack(date(2026, 11, 27))
            import_pack(db, pack)
            from slantindex.analysis import contributions
            old = pack["episode"][0]
            later = deepcopy(pack["episode"][3])
            later["revision"] = 2
            later["appearances"]["b"]["capacity"] = "independent"
            later["appearances"]["b"]["represents"] = None
            change = {"pack": {"mode":"demo","episode":[later]}}
            decide(db, ITEM, "accepted", "Synthetic episode evidence", change)
            rows = contributions(catalog(db), "cro-plus")
            for ep, expected in [(old,"ustav"),(later,"b")]:
                guest = [r for r in rows if r["person"] == "b" and r["episode"] == ep["id"]]
                self.assertEqual(len(guest), 2)
                self.assertEqual({r["axes"]["economic"]["subject"] for r in guest}, {expected})
            with self.assertRaisesRegex(ValueError, "Stale editorial revision"):
                decide(db, dict(ITEM, id="another"), "accepted", "Duplicate", change)
