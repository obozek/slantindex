from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, timedelta
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from slantindex import archive, history
from slantindex.schedule import source_url


class ArchiveIntegrityTests(unittest.TestCase):
    def test_simultaneous_schema_upgrade_preserves_existing_editorial_correction(self):
        with TemporaryDirectory() as tmp:
            database = Path(tmp) / "history.sqlite"
            first = Path(archive.__file__).with_name("migrations") / "001_schedule.sql"
            with closing(sqlite3.connect(database)) as old:
                old.executescript(first.read_text())
                old.execute("INSERT INTO repeat_correction VALUES ('cro-plus', 13, 0, 'Review', 'https://example.org')")
                old.commit()
            readers = Barrier(8)

            def upgrade(_):
                readers.wait(timeout=5)
                with closing(archive.connect(database)) as db:
                    return db.execute("SELECT repeat FROM repeat_correction WHERE source_id=13").fetchone()[0]

            with ThreadPoolExecutor(readers.parties) as pool:
                self.assertEqual(list(pool.map(upgrade, range(readers.parties))), [0] * readers.parties)
            with closing(archive.connect(database)) as db:
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                self.assertEqual(db.execute("SELECT count(*) FROM retrieval").fetchone()[0], 0)

    def test_failed_schema_upgrade_rolls_back_its_statements(self):
        with TemporaryDirectory() as tmp, closing(sqlite3.connect(":memory:")) as db:
            script = Path(tmp) / "001.sql"
            script.write_text("CREATE TABLE example(value TEXT DEFAULT 'one;two');\nINVALID;")
            with self.assertRaises(sqlite3.OperationalError):
                archive.migrate(db, [script])
            self.assertEqual(db.execute("SELECT count(*) FROM sqlite_schema WHERE name='example'").fetchone()[0], 0)
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 0)

    def test_concurrent_partial_backfills_merge_and_corrupt_retained_day_blocks_replacement(self):
        fixture = Path("tests/fixtures/2026-11-22.json").read_bytes()
        readers = Barrier(6)
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)

            def backfill(offset):
                day = date(2026, 11, 1) + timedelta(days=offset)
                body = fixture.replace(b"2026-11-22", day.isoformat().encode())
                body = body.replace(b"2026-11-23", (day + timedelta(days=1)).isoformat().encode())
                with closing(archive.connect(":memory:")) as db:
                    archive.import_day(db, day, body, source_url(day))
                    readers.wait(timeout=5)
                    history.write_month(db, day, day, directory)
                return str(day)

            with ThreadPoolExecutor(readers.parties) as pool:
                days = list(pool.map(backfill, range(readers.parties)))
            path = directory / "2026-11.json"
            rows = json.loads(path.read_text())
            self.assertEqual(set(rows), set(days))
            for row in rows.values():
                self.assertEqual(row["counts"], [3, 1, 0, 1, 2700])
            rows[days[0]]["counts"][-1] = 100000
            path.write_text(json.dumps(rows))
            previous = path.read_bytes()
            day = date(2026, 11, 22)
            with closing(archive.connect(":memory:")) as db:
                archive.import_day(db, day, fixture, source_url(day))
                with self.assertRaisesRegex(ValueError, "Invalid archive counts"):
                    history.write_month(db, day, day, directory)
            self.assertEqual(path.read_bytes(), previous)
