from contextlib import closing
from datetime import date
from email.message import Message
import hashlib
from io import BytesIO
from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from slantindex import retrieval
from slantindex.archive import connect
from slantindex.schedule import source_url


class RetrievalTests(unittest.TestCase):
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
