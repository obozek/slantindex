from copy import deepcopy
from datetime import date, datetime, timedelta
from fractions import Fraction
from pathlib import Path
import unittest

from scripts.verify_release import station_credits, verify as verify_release
from slantindex.analysis import applied_scores, contributions, measure, public_measure, window_rows
from slantindex.archive import connect
from slantindex.demo import demo_pack
from slantindex.editorial import catalog, import_pack, match_episode
from slantindex.release import build
from slantindex.schedule import timestamp

LAST = date(2026,11,27)


def credit(person, ep, minutes, score, status="scored", original=True):
    return dict(person=person, episode=ep, seconds=Fraction(minutes*60), original=original,
                axes={"economic":{"score":score,"status":status}})


class WeightTests(unittest.TestCase):
    def test_methodology_example_by_hand(self):
        rows=[credit("a","p",60,1),credit("b","p",20,-1),credit("c","p",10,None,"disputed"),
              credit("d","p",10,None,"awaiting")]
        time=measure(rows,"economic")
        self.assertEqual(time["index"],Fraction(1,2))
        self.assertEqual(time["coverage"],Fraction(4,5))
        self.assertEqual(time["reviewed"],Fraction(9,10))
        self.assertEqual(time["sensitivity"],[0,Fraction(4,5)])
        self.assertEqual(measure(rows,"economic","episode")["index"],0)
        public=public_measure(rows,"economic","time")
        self.assertIsNone(public["index"])
        self.assertIsNone(public["sensitivity"])
        self.assertEqual(public["reasons"],["guests","appearances"])

    def test_exact_threshold_and_each_side(self):
        rows=[credit(str(i%3),str(i),6,1) for i in range(10)]
        rows.append(credit("z","unknown",40,None,"awaiting"))
        self.assertEqual(public_measure(rows,"economic","time")["index"],1)
        rows[-1]["seconds"]+=1
        self.assertEqual(public_measure(rows,"economic","time")["reasons"],["coverage"])
        rows[-1]["seconds"]-=1
        rows[0]["original"]=False
        self.assertEqual(public_measure(rows,"economic","time")["reasons"],["appearances"])
        for r in rows:
            r["person"]="one"
        self.assertIn("guests",public_measure(rows,"economic","episode")["reasons"])

    def test_not_applicable_excluded_from_bounds_and_zero_is_scored(self):
        rows=[credit("a","p",10,0),credit("b","p",100,None,"inapplicable")]
        self.assertEqual(measure(rows,"economic")["sensitivity"],[0,0])
        self.assertIsNone(measure([],"economic")["coverage"])


class EditorialIntegration(unittest.TestCase):
    def setUp(self):
        self.db=connect(":memory:")
        self.addCleanup(self.db.close)
        self.pack=demo_pack(LAST)
        self.pack["episode"]=self.pack["episode"][:1]
        self.pack["airing"]=self.pack["airing"][:2]
        import_pack(self.db,self.pack)

    def rows(self):
        return contributions(catalog(self.db),"cro-plus")

    def test_first_and_edited_repeat_preserve_share_after_filtering(self):
        repeat=self.pack["airing"][1]
        lower,upper=timestamp(repeat["start"]),timestamp(repeat["end"])
        all_rows=window_rows(self.rows(),lower,upper,("guest","commentator"))
        self.assertEqual(sum(r["seconds"] for r in all_rows),900)
        self.assertFalse(any(r["original"] for r in all_rows))
        only_b=window_rows(self.rows(),lower,upper,("commentator",))
        self.assertEqual([(r["person"],r["seconds"]) for r in only_b],[("b",225)])
        first=self.pack["airing"][0]
        rows=window_rows(self.rows(),timestamp(first["start"]),upper,("guest","commentator"))
        self.assertEqual(sum(r["original"] for r in rows),4)
        self.assertEqual(sum(r["seconds"] for r in rows),2400)

    def test_overlapping_segments_and_duplicate_airtime(self):
        air=deepcopy(self.pack["airing"][0])
        air["segments"].append(dict(air["segments"][0],start=60,end=240))
        air["revision"]=2
        duplicate=dict(air,id="alternate-id",kind="unknown")
        import_pack(self.db,{"mode":"demo","airing":[air,duplicate]})
        selection=window_rows(self.rows(),timestamp(air["start"]),timestamp(air["end"]),("guest","commentator"))
        self.assertEqual(sum(r["seconds"] for r in selection),1500)
        self.assertEqual(sum(r["original"] for r in selection),4)

    def test_conflicting_simultaneous_credits_do_not_multiply_airtime(self):
        original = self.pack["airing"][0]
        conflicting = deepcopy(original)
        conflicting.update(id="other-copy", kind="unknown")
        conflicting["segments"] = [dict(start=60, end=120, people=["a"], estimated=False, complete=True)]
        import_pack(self.db, {"mode":"demo", "airing":[conflicting]})
        rows = window_rows(self.rows(), timestamp(original["start"]), timestamp(original["end"]), ("guest",))
        self.assertEqual(sum(r["seconds"] for r in rows), 1500 - 60)
        self.assertEqual(sum(r["original"] for r in rows), 4)

    def test_presenter_with_a_staff_role_does_not_halve_a_sole_guest(self):
        # m has the roles presenter and staff in this episode. In a 25-minute segment
        # with guest a only, a is the sole guest and receives all 1500 s (METHODOLOGY.md).
        # The old rule counted m as a second speaker and gave a 750 s.
        air = deepcopy(self.pack["airing"][0])
        air["revision"] = 2
        air["segments"] = [dict(start=0, end=1500, people=["a", "m"], estimated=False, complete=True),
                           dict(start=1500, end=1800, people=["m"], estimated=False, complete=True)]
        import_pack(self.db, {"mode": "demo", "airing": [air]})
        lower, upper = timestamp(air["start"]), timestamp(air["end"])
        guests = window_rows(self.rows(), lower, upper, ("guest", "commentator"))
        self.assertEqual({r["person"]: (r["seconds"], r["estimated"]) for r in guests if r["seconds"]},
                         {"a": (1500, 0)})
        replay = station_credits({"station": "cro-plus", "records": catalog(self.db)}, lower, upper)
        self.assertEqual(replay[air["id"], "a"]["seconds"], 1500)
        self.assertEqual(replay[air["id"], "a"]["estimated"], 0)

        # When both participants have an external role, they share the segment.
        episode = deepcopy(self.pack["episode"][0])
        episode["revision"] = 2
        episode["appearances"]["m"]["roles"] = ["presenter", "commentator"]
        air["revision"] = 3
        air["segments"] = air["segments"][:1]
        import_pack(self.db, {"mode": "demo", "episode": [episode], "airing": [air]})
        guests = window_rows(self.rows(), lower, upper, ("guest", "commentator"))
        expected = {"a": (750, 750), "m": (750, 750)}
        self.assertEqual({r["person"]: (r["seconds"], r["estimated"]) for r in guests if r["seconds"]}, expected)
        replay = station_credits({"station": "cro-plus", "records": catalog(self.db)}, lower, upper)
        self.assertEqual({p: (replay[air["id"], p]["seconds"], replay[air["id"], p]["estimated"])
                          for p in expected}, expected)

    def test_overlap_with_another_episode_with_unknown_participants(self):
        first = self.pack["airing"][0]
        episode = dict(self.pack["episode"][0], id="other-episode", appearances={})
        start = datetime.fromisoformat(first["start"])
        other = dict(first, id="other-airing", episode=episode["id"], kind="unknown",
                     start=(start + timedelta(minutes=10)).isoformat(),
                     end=(start + timedelta(minutes=15)).isoformat(), segments=[])
        import_pack(self.db, {"mode": "demo", "episode": [episode], "airing": [other]})
        lower, upper = timestamp(first["start"]), timestamp(first["end"])
        selected = window_rows(self.rows(), lower, upper, ("guest", "commentator"))
        # Four guests share the 25-minute interview. A different programme claims
        # minutes 10–15, leaving (25 - 5) / 4 = 5 minutes per guest.
        self.assertEqual({r["person"]: r["seconds"] for r in selected}, dict.fromkeys("abcd", 300))
        self.assertEqual(sum(r["original"] for r in selected), 4)
        replay = station_credits({"station": "cro-plus", "records": catalog(self.db)}, lower, upper)
        self.assertEqual({p: r["seconds"] for (_, p), r in replay.items() if "guest" in r["roles"]},
                         dict.fromkeys("abcd", 300))

    def test_revision_and_actual_change_on_a_repeat(self):
        original=next(r for r in self.pack["assessment"] if r["id"]=="ustav-economic")
        import_pack(self.db,{"mode":"demo","assessment":[dict(original,revision=2,score=-2)]})
        self.assertEqual({r["axes"]["economic"]["score"] for r in self.rows() if r["person"]=="b"},{-2})
        cutoff=self.pack["airing"][1]["start"][:10]
        import_pack(self.db,{"mode":"demo","assessment":[dict(original,revision=3,score=-2,until=cutoff),
                    dict(original,id="new-position",since=cutoff,score=2)]})
        repeat=[r for r in self.rows() if r["person"]=="b" and not r["first"]][0]
        self.assertEqual(repeat["axes"]["economic"]["score"],-2)
        after=dict(self.pack["episode"][0],id="later",made=cutoff)
        air=dict(self.pack["airing"][0],id="later-air",episode="later",start=cutoff+"T14:00:00+02:00",
                 end=cutoff+"T14:30:00+02:00")
        import_pack(self.db,{"mode":"demo","episode":[after],"airing":[air]})
        self.assertEqual(next(r for r in self.rows() if r["episode"]=="later" and r["person"]=="b")
                         ["axes"]["economic"]["score"],2)

    def test_fractional_audio_offsets_survive_import_window_and_export(self):
        air = self.pack["airing"][0]
        # The interval 0.1–1.3 seconds lasts 1.2 seconds. Its three guests get
        # 0.4 seconds each, or 0.1 each when the window starts one second in.
        segment = dict(start=0.1, end=1.3, people=["a","b","c"], complete=True, estimated=False)
        import_pack(self.db, {"mode": "demo", "airing": [dict(air, revision=2, segments=[segment])]})
        lower, upper = timestamp(air["start"]) + 1, timestamp(air["end"])
        clipped = window_rows(self.rows(), lower, upper, ("guest",))
        self.assertEqual({r["person"]: r["seconds"] for r in clipped}, dict.fromkeys("abc", Fraction(1, 10)))
        public = build(self.db, LAST, "demo", Path("data/archive"))
        for person in "abc":
            self.assertEqual(public["ledger"][air["id"] + "/" + person]["seconds"], Fraction(2, 5))
        replay = station_credits(public, lower, upper)
        self.assertEqual({p: r["estimated"] for (_, p), r in replay.items()}, dict.fromkeys("abc", Fraction(1, 10)))

    def test_earlier_airing_conflicts_with_later_station_premiere(self):
        first = self.pack["airing"][0]
        prior = dict(first, id="earlier-airing",
                     start=(datetime.fromisoformat(first["start"]) - timedelta(days=1)).isoformat(),
                     end=(datetime.fromisoformat(first["end"]) - timedelta(days=1)).isoformat())
        import_pack(self.db, {"mode": "demo", "episode": [
            dict(self.pack["episode"][0], revision=2, made=prior["start"][:10])]})
        for kind in ("repeat", "unknown"):
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "earlier airing"):
                import_pack(self.db, {"mode": "demo", "airing": [dict(prior, kind=kind)]})
            self.assertNotIn(prior["id"], catalog(self.db)["airing"])
        # Legacy databases and already-exported releases need the same check.
        legacy = catalog(self.db)
        legacy["airing"][prior["id"]] = dict(prior, kind="repeat")
        with self.assertRaisesRegex(ValueError, "earlier airing"):
            contributions(legacy, "cro-plus")
        snapshot = build(self.db, LAST, "demo", Path("data/archive"))
        snapshot["records"]["airing"][prior["id"]] = dict(prior, kind="repeat")
        with self.assertRaisesRegex(ValueError, "Conflicting first broadcast"):
            verify_release(snapshot)
        # Another station can have shown this episode earlier. Correcting both
        # Plus records in the same revision batch then moves its premiere once.
        import_pack(self.db, {"mode": "demo", "airing": [dict(prior, id="other-station", station="other")]})
        import_pack(self.db, {"mode": "demo", "airing": [prior, dict(first, kind="repeat", revision=2)]})
        guests = window_rows(self.rows(), timestamp(first["start"]), timestamp(first["end"]), ("guest",))
        self.assertEqual(sum(r["original"] for r in guests), 0)
        earlier_guests = window_rows(self.rows(), timestamp(prior["start"]), timestamp(prior["end"]), ("guest",))
        self.assertEqual(sum(r["original"] for r in earlier_guests), 4)

    def test_independent_axes_and_nonpublic_personal_fallback(self):
        c=self.pack["assessment"][0]
        private=dict(c,id="private",subject="c",score=-2,publishable=False)
        public=dict(c,id="override",subject="c",axis="cultural",score=1)
        import_pack(self.db,{"mode":"demo","assessment":[private,public]})
        row=next(r for r in self.rows() if r["person"]=="c")
        self.assertEqual(row["axes"]["economic"]["subject"],"strana")
        self.assertEqual(row["axes"]["cultural"]["subject"],"c")

    def test_import_replay_and_transaction_rollback(self):
        before=self.rows()
        import_pack(self.db,self.pack)
        self.assertEqual(before,self.rows())
        with self.assertRaises((KeyError,ValueError)):
            import_pack(self.db,{"mode":"demo","airing":[dict(self.pack["airing"][0],id="broken",episode="missing")]})
        self.assertEqual(before,self.rows())

    def test_ambiguous_sources_and_fixture_release_guard(self):
        slot=dict(show="s",start="2026-11-02",duration=120,description="Exact text")
        self.assertIsNone(match_episode(slot,[dict(slot,id="e"),dict(slot,id="f")]))
        self.assertEqual(match_episode(dict(slot,episodeId="f"),[dict(slot,id="f")]),"f")
        with self.assertRaises(ValueError):
            build(self.db,LAST,"observed",Path("data/archive"))
