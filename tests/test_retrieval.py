from contextlib import closing, redirect_stderr, redirect_stdout
from datetime import date
from email.message import Message
import hashlib
from http.client import IncompleteRead
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from slantindex import history, retrieval
from slantindex.archive import connect, import_day
from slantindex.schedule import source_url


class RetrievalTests(unittest.TestCase):
    def test_interrupted_history_refresh_keeps_day_and_recovers_the_following_one(self):
        first, last = date(2026, 11, 21), date(2026, 11, 22)
        data = Path("tests/fixtures/2026-11-22.json").read_bytes()
        previous_day = data.replace(b"2026-11-22", b"2026-11-21").replace(b"2026-11-23", b"2026-11-22")
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            database = directory / "schedule.sqlite"
            with closing(connect(database)) as db:
                import_day(db, first, previous_day, source_url(first))
            args = ["history", "--refresh", "--from", str(first), "--to", str(last),
                    "--db", str(database), "--out", tmp]
            response = BytesIO(data)
            response.status, response.headers = 200, {}
            with (
                patch.object(sys, "argv", args),
                patch.object(history, "sleep"),
                patch.object(retrieval, "urlopen", side_effect=[IncompleteRead(b"unfinished"), response]),
                redirect_stdout(StringIO()),
                redirect_stderr(StringIO()),
            ):
                self.assertEqual(history.main(), 1)
            days = json.loads((directory / "2026-11.json").read_text())
            self.assertEqual(set(days), {str(first), str(last)})
            for day in days.values():
                self.assertEqual(day["counts"], [3, 1, 0, 1, 2700])

    def test_partial_http_success_preserves_entire_day_and_its_validator(self):
        day = date(2026, 11, 22)
        data = Path("tests/fixtures/2026-11-22.json").read_bytes()
        fragment = json.dumps({"data": json.loads(data)["data"][:1]}).encode()
        with closing(connect(":memory:")) as db:
            full = BytesIO(data)
            full.status, full.headers = 200, {"ETag": '"complete"'}
            with patch.object(retrieval, "urlopen", return_value=full):
                retrieval.refresh(db, day)
            partial = BytesIO(fragment)
            partial.status, partial.headers = 206, {"ETag": '"partial"'}
            with patch.object(retrieval, "urlopen", return_value=partial), self.assertRaisesRegex(ValueError, "206"):
                retrieval.refresh(db, day)
            self.assertEqual(tuple(db.execute("SELECT http_status, etag, body_sha256 FROM retrieval").fetchone()),
                             (200, '"complete"', hashlib.sha256(data).hexdigest()))
            self.assertEqual(db.execute("SELECT count(*) FROM broadcast").fetchone()[0], 3)

    def test_conditional_refresh_and_failed_parse_preserve_accepted_day(self):
        day = date(2026,11,22)
        data = Path("tests/fixtures/2026-11-22.json").read_bytes()
        with closing(connect(":memory:")) as db:
            response = BytesIO(data)
            response.status, response.headers = 200, {"ETag": '"example"'}
            with patch.object(retrieval, "urlopen", return_value=response):
                retrieval.refresh(db, day)
            with patch.object(retrieval, "urlopen", side_effect=HTTPError(
                    source_url(day),304,"Not modified",Message(),None)) as http:
                retrieval.refresh(db, day)
                self.assertEqual(http.call_args.args[0].get_header("If-none-match"), '"example"')
            broken = BytesIO(b"{}")
            broken.status, broken.headers = 200, {"ETag": '"broken"'}
            with patch.object(retrieval, "urlopen", return_value=broken), self.assertRaises(KeyError):
                retrieval.refresh(db, day)
            saved = db.execute("SELECT * FROM retrieval").fetchone()
            self.assertEqual(saved["http_status"],304)
            self.assertEqual(saved["body_sha256"],hashlib.sha256(data).hexdigest())
            self.assertEqual(saved["etag"], '"example"')
            self.assertEqual(db.execute("SELECT count(*) FROM broadcast").fetchone()[0],3)
