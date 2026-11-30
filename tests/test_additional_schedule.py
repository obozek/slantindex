from contextlib import closing
from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from scripts.export_public_sqlite import populate
from scripts.verify_release import compare_archived, source_entries, verify, verify_day
from slantindex.archive import connect, import_day
from slantindex.release import build, json_value
from slantindex.schedule import source_url
from slantindex.schedule_evidence import write_evidence


class AdditionalScheduleTests(unittest.TestCase):
    def test_daily_projection_supplies_missing_day_and_partial_entries_without_participant_audit(self):
        day, previous = date(2026, 11, 22), date(2026, 11, 21)
        source = Path("tests/fixtures/2026-11-22.json").read_bytes()
        with TemporaryDirectory() as tmp, closing(connect(":memory:")) as db:
            root = Path(tmp)
            daily = root / "schedules" / "daily"
            daily.mkdir(parents=True)
            for name in ("organization-proposals.json", "institutions.json"):
                (root / name).write_text("[]")
            (root / f"{day}.json").write_bytes(source)
            write_evidence(root, day, day, daily / f"{day}.csv")
            (root / "2026-11.json").write_text(json.dumps({
                str(previous): dict(source=source_url(previous), counts=[2, 0, 0, 0, 600])}))
            release = json.loads(json.dumps(build(db, day, "observed", root, research_dir=root), default=json_value))
            self.assertEqual((release["recovered"], release["slots"], release["coveredSeconds"]), (2, 5, 3300))
            self.assertEqual(set(release["scheduleEntries"]), {str(day)})
            self.assertNotIn("additionalSchedules", release)
            self.assertIsNone(release["researchWindow"])
            self.assertEqual(verify(release)["archivedSchedule"]["days"], 1)
            baseline = json.loads(json.dumps(build(db, previous, "observed", root, research_dir=root), default=json_value))
            self.assertEqual(baseline["slots"], 2)
            self.assertIn(str(day), baseline["additionalSchedules"])
            import_day(db, day, source, source_url(day))
            with db:
                db.execute("INSERT INTO repeat_correction VALUES ('cro-plus', 12, 1, 'Reviewed', 'https://example.org')")
            corrected = build(db, day, "observed", root, research_dir=root)
            self.assertEqual(corrected["days"][-1]["repeatSlots"], 2)
            self.assertIsNone(corrected["scheduleEntries"])

    def test_day_replays_without_changing_monthly_totals_and_rejects_conflicting_inputs(self):
        day, last = date(2026, 10, 28), date(2026, 11, 27)
        source = Path("tests/fixtures/2026-11-22.json").read_bytes()
        source = source.replace(b"2026-11-22", b"2026-10-28").replace(b"2026-11-23", b"2026-10-29")
        # 10 + 23 minutes overlap for 3 minutes. Only 15 minutes of the night slot fall on this day.
        counts = [3, 1, 0, 1, (10 + 23 - 3 + 15) * 60]
        with TemporaryDirectory() as tmp, closing(connect(":memory:")) as db:
            root = Path(tmp)
            folder = root / "schedules" / "daily"
            folder.mkdir(parents=True)
            (root / "broadcasts").mkdir()
            for name in ("organization-proposals.json", "institutions.json"):
                (root / name).write_text("[]")
            for key in (day, last):
                (root / f"{key:%Y-%m}.json").write_text(json.dumps({str(key): dict(source=source_url(key), counts=counts)}))
            raw = json.loads(source)
            slot = raw["data"][1]
            recording = dict(show=slot["title"], date=str(day), organizations=[], topic="Synthetic interview",
                             source="https://www.mujrozhlas.cz/fixture", slots=[
                                 dict(id=slot["id"], start=slot["since"], end=slot["till"], repeat=False)])
            (root / "broadcasts" / "fixture.json").write_text(json.dumps([recording]))

            def publish():
                return json.loads(json.dumps(build(db, last, "observed", root, research_dir=root), default=json_value))

            baseline = publish()
            (root / f"{day}.json").write_bytes(source)
            write_evidence(root, day, day, folder / f"{day}.csv")
            edition = publish()
            supplemental = edition["additionalSchedules"][str(day)]
            self.assertEqual({k: v for k, v in edition.items() if k != "additionalSchedules"}, baseline)
            self.assertEqual(supplemental["schedule"]["coveredSeconds"], 2700)
            self.assertEqual(supplemental["airings"][0]["id"], 12)
            self.assertIsNone(supplemental["airings"][0]["estimatedMinutes"])
            self.assertEqual(verify(edition)["scheduled"], 3)
            self.assertEqual(verify_day(edition, day, source_entries(raw))["matched"], 1)
            with closing(sqlite3.connect(":memory:")) as public:
                populate(public, edition)
                self.assertEqual(public.execute("SELECT slots, covered_seconds FROM additional_day").fetchall(), [(3, 2700)])
                self.assertEqual(public.execute("""
                    SELECT day, title, recording FROM additional_schedule_entry
                    JOIN additional_recording_match USING(day, id)
                """).fetchall(), [(str(day), slot["title"], recording["source"])])
                self.assertEqual(public.execute("SELECT count(*) FROM airing").fetchone()[0], 0)
            bad_source = deepcopy(raw)
            bad_source["data"][0]["title"] = "Changed upstream"
            with self.assertRaisesRegex(ValueError, "source slot"):
                compare_archived(edition, {str(day): source_entries(bad_source)})
            supplemental["airings"][0]["repeat"] = True
            with self.assertRaisesRegex(ValueError, "ČRo slot"):
                verify(edition)
            supplied = {str(day): dict(source=source_url(day), counts=[4, 1, 0, 1, 2700])}
            (root / "2026-10.json").write_text(json.dumps(supplied))
            with self.assertRaisesRegex(ValueError, "conflicts with archived"):
                publish()
