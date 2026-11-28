from copy import deepcopy
from datetime import date
from fractions import Fraction
from pathlib import Path
import unittest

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
