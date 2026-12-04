from contextlib import closing, redirect_stderr
from datetime import date, timedelta
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from scripts.verify_deployment import verify
from slantindex import history, release
from slantindex.archive import connect, import_day
from slantindex.demo import demo_pack
from slantindex.editorial import import_pack
from slantindex.schedule import source_url

LAST = date(2026, 11, 27)
FIXTURE_DATE = date(2026, 11, 22)
FIXTURE = Path(__file__).parent / "fixtures/2026-11-22.json"


class ReleaseBoundaries(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_cli_preserves_database_for_direct_and_aliased_paths(self):
        path = self.root / "source.sqlite"
        connect(path).close()
        alias = self.root / "other"
        alias.symlink_to(path)
        before = path.read_bytes()
        for dest in (path, alias):
            with self.subTest(dest=dest), patch.object(sys, "argv", [
                "release", "--db", str(path), "--out", str(dest)
            ]), redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
                release.main()
            self.assertNotEqual(error.exception.code, 0)
            self.assertEqual(path.read_bytes(), before)

    def test_month_writer_checks_source_before_replacing_file(self):
        with closing(connect(":memory:")) as db:
            for origin in (source_url(FIXTURE_DATE), "fixture:2026-11-22"):
                import_day(db, FIXTURE_DATE, FIXTURE.read_bytes(), origin)
                if origin.startswith("https"):
                    history.write_month(db, FIXTURE_DATE, FIXTURE_DATE, self.root)
                    before = (self.root / "2026-11.json").read_bytes()
                else:
                    with self.assertRaisesRegex(ValueError, "Unverified schedule source"):
                        history.write_month(db, FIXTURE_DATE, FIXTURE_DATE, self.root)
            self.assertEqual((self.root / "2026-11.json").read_bytes(), before)
            self.assertEqual(release.observed_days(self.root)[str(FIXTURE_DATE)]["slots"], 3)

    def test_month_reader_rejects_unknown_or_mismatched_source(self):
        for row in ([1,0,0,0,30], {"counts":[1,0,0,0,30], "source":source_url(LAST)}):
            (self.root / "2026-11.json").write_text(json.dumps({str(FIXTURE_DATE):row}))
            with self.assertRaisesRegex(ValueError, "Unverified archive source"):
                release.observed_days(self.root)

    def test_empty_and_partial_recovery_exit_unsuccessfully(self):
        def run(first):
            with patch.object(sys, "argv", ["history","--from",str(first),"--to",str(FIXTURE_DATE),
                    "--db",str(self.root/"data.sqlite"),"--out",str(self.root)]), patch.object(
                    history, "refresh", side_effect=lambda db, d: import_day(db, d, FIXTURE.read_bytes()
                    if d == FIXTURE_DATE and first != FIXTURE_DATE else b'{"data":[]}', source_url(d))), patch.object(history, "sleep"):
                return history.main()
        self.assertEqual(run(FIXTURE_DATE), 1)
        self.assertFalse((self.root/"2026-11.json").exists())
        self.assertEqual(run(FIXTURE_DATE - timedelta(days=1)), 1)
        self.assertEqual(list(release.observed_days(self.root)), [str(FIXTURE_DATE)])

    def test_optional_disputed_evidence_and_private_keys(self):
        pack = demo_pack(LAST)
        scored, disputed = pack["assessment"][0], pack["assessment"][-1]
        scored["evidence"]["editorNotes"] = "private-marker"
        pack["airing"][0]["segments"][0]["researchNotes"] = "private-marker"
        disputed.pop("evidence")
        disputed.pop("score")
        with closing(connect(":memory:")) as db:
            import_pack(db, pack)
            snapshot = release.build(db, LAST, "demo", self.root)
        approved = snapshot["records"]["assessment"]
        self.assertIsNone(approved[disputed["id"]]["evidence"])
        self.assertIsNone(approved[disputed["id"]]["score"])
        self.assertEqual(approved[scored["id"]]["evidence"]["url"], "#doklad-model")
        self.assertNotIn("private-marker", json.dumps(snapshot, default=release.json_value))

    def test_headline_and_last_trend_point_use_same_window_and_completeness(self):
        pack = demo_pack(LAST)
        # Fictional records with valid external evidence exercise the observed export in isolation.
        pack["mode"] = "observed"
        pack["privacyDecision"] = {key: "synthetic verification" for key in
            ("reference","controller","purpose","lawfulBasis","retention","reviewer","sensitiveBasis")}
        url = "https://example.org/fixture"
        for item in pack["episode"] + pack["airing"]:
            item["source"] = url
        for ep in pack["episode"]:
            for credit in ep["appearances"].values():
                credit["source"] = url
        for assessment in pack["assessment"]:
            assessment["evidence"]["url"] = url
            assessment["personalDecisionReference"] = "fixture private decision"
        with closing(connect(":memory:")) as db:
            import_pack(db, pack, allow_identifiable=True)
            with self.assertRaisesRegex(ValueError, "Missing publication approval"):
                release.build(db, LAST, "observed", self.root)
            approvals = {f"{r['kind']}/{r['id']}": dict(digest=r["digest"], formats=["pages","download"],
                         reviewer="fixture", decisionReference="synthetic-test")
                         for r in db.execute("SELECT * FROM current_record")}
            for complete in (False, True):
                if complete:
                    months = {}
                    for i in range(90):
                        day = LAST - timedelta(days=i)
                        months.setdefault(str(day)[:7], {})[str(day)] = {"source":source_url(day),"counts":[1,0,0,0,600]}
                    for key, rows in months.items():
                        (self.root / (key+".json")).write_text(json.dumps(rows))
                result = release.build(db, LAST, "observed", self.root, approvals=approvals)
                self.assertTrue(all("segments" not in air for air in result["records"]["airing"].values()))
                for slug in ("prehled","porad/rozhovor"):
                    view = result["views"][slug]
                    selected = view["filters"]["externi"]
                    point = selected["trend"][-1]
                    self.assertEqual(view["first"], point["start"])
                    for axis in ("economic","cultural"):
                        m = selected["summary"]["axes"][axis]["time"]
                        self.assertEqual(m["index"], point[axis])
                        self.assertEqual(m["index"] is not None, complete)

    def test_withdrawal_and_older_import_cannot_republish_a_name(self):
        policy = {key: "synthetic" for key in ("reference","controller","purpose","lawfulBasis","retention","reviewer")}
        entity = dict(id="person", revision=1, type="person", name="SYNTHETIC-WITHDRAWN-MARKER")
        pack = {"mode":"observed", "entity":[entity], "privacyDecision":policy}
        with closing(connect(":memory:")) as db:
            with self.assertRaisesRegex(ValueError, "documented operator"):
                import_pack(db, dict(pack, privacyDecision={}), allow_identifiable=True)
            import_pack(db, pack, allow_identifiable=True)
            with self.assertRaisesRegex(ValueError, "publication approval"):
                release.build(db, LAST, "observed", self.root)
            import_pack(db, dict(pack,entity=[dict(entity,revision=2,withdrawn=True)]), allow_identifiable=True)
            import_pack(db, pack, allow_identifiable=True)
            public = release.build(db, LAST, "observed", self.root)
            self.assertNotIn(entity["name"], json.dumps(public, default=release.json_value))
            self.assertNotIn("osoba/person", public["views"])

    def test_malformed_withdrawn_flag_cannot_skip_approval(self):
        # Before: withdrawn="" skipped the approval check (SQL reads "" as withdrawn) while
        # catalog() published the record (Python reads "" as not withdrawn).
        policy = {key: "synthetic" for key in ("reference","controller","purpose","lawfulBasis","retention","reviewer")}
        entity = dict(id="person", revision=1, type="person", name="SYNTHETIC-MALFORMED-MARKER", withdrawn="")
        with closing(connect(":memory:")) as db:
            for value in ("", [], {}, 0):
                with self.assertRaisesRegex(ValueError, "withdrawn must be true or false"):
                    import_pack(db, {"mode":"observed", "entity":[dict(entity, withdrawn=value)],
                                     "privacyDecision":policy}, allow_identifiable=True)
            # A database written before this check is refused at release time.
            with db:
                db.execute("INSERT INTO collection VALUES (1,'observed')")
                db.execute("INSERT INTO editorial_record VALUES ('entity','person',1,?,'x')", (json.dumps(entity),))
            with self.assertRaisesRegex(ValueError, "withdrawn must be true or false: entity/person"):
                release.build(db, LAST, "observed", self.root)

    def test_deployment_rejects_stale_html_css_and_data(self):
        (self.root / "_astro").mkdir()
        (self.root / "overeni").mkdir()
        paths = {"/": "index.html", "/overeni/": "overeni/index.html", "/_astro/main.css": "_astro/main.css"}
        for name in ("data.json", "summary.json", "schedule.json", "llms.txt", "slantindex.sqlite", "verify_release.py"):
            paths["/" + name] = name
        for path in paths.values():
            (self.root/path).write_text(path)
        for stale in (None, *paths):
            def fetch(request, timeout):
                route = urlsplit(request.full_url).path
                return BytesIO(b"old" if route == stale else paths[route].encode())
            if stale:
                with self.assertRaisesRegex(ValueError, "Deployed file differs"):
                    verify(self.root, "https://site.example", "test", fetch)
            else:
                verify(self.root, "https://site.example", "test", fetch)
