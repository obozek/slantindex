"""Compare the small public snapshot with its rendered release in either mode."""
import argparse
from contextlib import closing
from datetime import date
import json
import re
import sqlite3
import sys
from pathlib import Path


def check(root, research_dir=None, months=None):
    release = json.loads((root / "data.json").read_text())
    summary = json.loads((root / "summary.json").read_text())
    guide = (root / "llms.txt").read_text()
    assert summary["version"] == 1
    assert summary["mode"] == release["mode"] and summary["station"] == release["station"]
    assert summary["period"] == dict(first=release["first"], last=release["last"], timeZone="Europe/Prague")
    assert summary["schedule"] == dict(availableDays=release["recovered"], slots=release["slots"])
    assert summary["matched"] == dict(recordings=len(release["broadcasts"]),
                                      airings=sum(len(ep["slots"]) for ep in release["broadcasts"]))
    source = release["views"]["prehled"]["filters"]["externi"]["summary"]["axes"]
    for axis in ("economic", "cultural"):
        assert summary["axes"][axis] == {k: source[axis]["time"][k] for k in ("index", "coverage", "reasons")}
    audit = release["researchWindow"]
    assert summary["auditedSample"] == (None if audit is None else dict(
        guests=audit["guests"], recordings=audit["episodes"], airings=audit["airings"], estimatedMinutes=audit["minutes"]))
    if audit:
        for axis, approved in audit["approved"].items():
            assert summary["axes"][axis]["coverage"] == approved["coverage"]
    assert release["first"] in guide and release["last"] in guide
    assert ("Modelová ukázka" in guide) == (release["mode"] == "demo")
    for url in re.findall(r"\]\((/[^)]+)\)", guide):
        path = root / url.lstrip("/")
        assert (path / "index.html" if url.endswith("/") else path).is_file(), url
    path = (root / "slantindex.sqlite").resolve()
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("SELECT mode, first, last FROM edition").fetchone() == (
            release["mode"], release["first"], release["last"])
        assert dict(db.execute("SELECT name, score FROM axis")) == {
            axis: row["index"] for axis, row in summary["axes"].items()}
        assert db.execute("SELECT count(*) FROM recording").fetchone()[0] == summary["matched"]["recordings"]
        assert dict(db.execute("SELECT source, listed_guest_count FROM recording")) == {
            ep["source"]: ep.get("listedGuestCount") for ep in release["broadcasts"]}
        assert db.execute("SELECT count(*) FROM airing").fetchone()[0] == summary["matched"]["airings"]
        hours = [(h["slotId"], h["show"], h["start"], h["schedule"], h["audio"]["url"], h["audio"]["sha256"])
                 for h in release["stationCues"]]
        station_segments = [(h["slotId"], i, c["kind"], *c["intro"], *c["exit"])
                            for h in release["stationCues"] for i, c in enumerate(h["segments"], 1)]
        assert sorted(hours) == db.execute("SELECT * FROM station_hour ORDER BY slot_id").fetchall()
        assert sorted(station_segments) == db.execute("SELECT * FROM station_cue ORDER BY slot_id,ordinal").fetchall()
        assert summary["stationCues"] == {"airings": len(hours), "segments": len(station_segments)}
        excerpt_rows = [(e["source"], e["show"], e["date"], e["slotId"], e["start"], e["schedule"],
                         e["audio"]["url"], e["audio"]["sha256"], e["aircheck"]["url"], e["aircheck"]["sha256"])
                        for e in release["excerpts"]]
        segments = [(e["source"], i, s["kind"], *s["intro"], *s["exit"], s["coreSeconds"])
                    for e in release["excerpts"] for i, s in enumerate(e["segments"], 1)]
        assert sorted(excerpt_rows) == db.execute("SELECT * FROM excerpt ORDER BY source").fetchall()
        assert sorted(segments) == db.execute("SELECT * FROM excerpt_segment ORDER BY excerpt, ordinal").fetchall()
        windows = [(e["source"], i, a, b, s.get("aircheck", {}).get("slotId", e["slotId"]),
                    s.get("aircheck", e["aircheck"])["url"], s.get("aircheck", e["aircheck"])["sha256"])
                   for e in release["excerpts"]
                   for i, s in enumerate(e["segments"], 1) for a, b in s.get("aircheckWindows", [])]
        assert sorted(windows) == db.execute(
            "SELECT * FROM excerpt_aircheck_interval ORDER BY excerpt,segment,start_second").fetchall()
        assert summary["excerpts"] == {"recordings": len(excerpt_rows), "segments": len(segments)}
        cues = [(slot["id"], i, pair.get("recording", {}).get("url", slot["interviewCues"]["audio"]),
                 pair.get("recording", {}).get("sha256", slot["interviewCues"]["sha256"]),
                 *pair["intro"], *pair["exit"]) for ep in release["broadcasts"] for slot in ep["slots"]
                for i, pair in enumerate(slot.get("interviewCues", {}).get("windows", []), 1)]
        assert sorted(cues) == db.execute("SELECT * FROM interview_cue ORDER BY airing, ordinal").fetchall()
        assert summary["interviewCues"] == {"airings": len({cue[0] for cue in cues}), "interviews": len(cues)}
        windows = [(slot["id"], i, w) for ep in release["broadcasts"] for slot in ep["slots"]
                   for i, w in enumerate(slot.get("interviewCues", {}).get("windows", []), 1)]
        roles = sorted((slot, i, role) for slot, i, w in windows for role in w.get("roles", []))
        inserts = sorted((slot, i, a, b) for slot, i, w in windows for a, b in w.get("recordedInsertWindows", []))
        assert inserts == db.execute("SELECT * FROM interview_insert ORDER BY airing,ordinal,start_second").fetchall()
        measured = sorted((slot, i, w["verifiedCoreSeconds"]) for slot, i, w in windows if "verifiedCoreSeconds" in w)
        assert roles == db.execute("SELECT * FROM interview_role ORDER BY airing,ordinal,role").fetchall()
        assert measured == db.execute("SELECT * FROM interview_measurement ORDER BY airing,ordinal").fetchall()
        assert summary["interviewMeasurements"] == {"interviews": len(measured),
                                                   "verifiedCoreSeconds": sum(seconds for _, _, seconds in measured)}
        archive_clips = [(ep["source"], c["source"], c["topic"], c["archiveSeconds"])
                         for ep in release["broadcasts"] for c in ep.get("clips", [])]
        clip_intervals = [(ep["source"], c["source"], *w) for ep in release["broadcasts"]
                          for c in ep.get("clips", []) for w in c.get("editionWindows", [])]
        assert sorted(clip_intervals) == db.execute(
            "SELECT * FROM clip_interval ORDER BY recording,source,start_second").fetchall()
        credit_rows = [(ep["source"], c["source"], i, cue["kind"], *cue["window"], ep["creditAudio"]["url"],
                        ep["creditAudio"]["sha256"]) for ep in release["broadcasts"] for c in ep.get("clips", [])
                       for i, cue in enumerate(c.get("creditCues", []), 1)]
        assert summary["clipCredits"] == {kind: len({row[:2] for row in credit_rows if row[3] == kind})
                                          for kind in ("capacity", "author", "reader")}
        conflicts = [(ep["source"], clip["source"], c["announcedTopic"], *c["intro"], *c["exit"], *c["content"])
                     for ep in release["broadcasts"] for clip in ep.get("clips", [])
                     if (c := clip.get("announcementConflict"))]
        assert sorted(conflicts) == db.execute("SELECT * FROM clip_announcement_conflict ORDER BY recording, source").fetchall()
        assert summary["clipTopicConflicts"] == len(conflicts)
        author_roles = [(ep["source"], clip["source"], clip["authorRole"]["role"], clip["authorRole"]["source"])
                        for ep in release["broadcasts"] for clip in ep.get("clips", []) if "authorRole" in clip]
        assert sorted(author_roles) == db.execute("SELECT * FROM clip_author_role ORDER BY recording, source").fetchall()
        role_counts = {role: sum(row[2] == role for row in author_roles)
                       for role in ("station_commentator", "external_commentator")}
        role_counts["undocumented"] = sum(len(ep.get("clips", [])) for ep in release["broadcasts"]) - len(author_roles)
        assert summary["clipAuthorRoles"] == role_counts
        assert sorted(credit_rows) == db.execute("SELECT * FROM clip_credit ORDER BY recording, source, ordinal").fetchall()
        assert sorted(archive_clips) == db.execute("SELECT * FROM clip ORDER BY recording, source").fetchall()
        assert summary["archiveClips"] == dict(editions=len({c[0] for c in archive_clips}), links=len(archive_clips),
                                               recordings=len({c[1] for c in archive_clips}))
        assert db.execute("SELECT count(*) FROM airtime").fetchone()[0] == len(release["airtime"])
        if audit:
            assert db.execute("SELECT * FROM sample").fetchone() == tuple(
                audit[k] for k in ("guests", "episodes", "airings", "minutes"))
            assert dict(db.execute("SELECT show, guests FROM show_sample")) == {
                name: row["guests"] for name, row in audit["shows"].items()}
            minutes = db.execute("SELECT coalesce(sum(minutes), 0) FROM airtime").fetchone()[0]
            assert abs(minutes - audit["minutes"]) < 1e-6
    if research_dir is not None:
        from slantindex.archive import connect
        from slantindex.release import ROOT, build

        if release["mode"] != "observed":
            raise ValueError("--research-dir verifies an observed edition")
        with closing(connect(":memory:")) as db:
            rebuilt = build(db, date.fromisoformat(release["last"]), "observed",
                            months or ROOT / "data/archive", research_dir=research_dir)
        for field in ("broadcasts", "excerpts", "stationCues", "researchWindow", "airtime", "institutions", "positionSources"):
            if rebuilt[field] != release[field]:
                raise ValueError(f"Public {field} differs from research bundle {research_dir}")
        print("Verified recordings, excerpts, station-hour cues, audited sample, airtime, institutions and position sources against the research bundle.")
    print("Public summary, provenance and guide links match the full release.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path)
    parser.add_argument("--research-dir", type=Path, help="Reproduce the observed research fields in memory")
    parser.add_argument("--months", type=Path, help="Monthly schedule archive used with --research-dir")
    args = parser.parse_args()
    if args.months and not args.research_dir:
        parser.error("--months requires --research-dir")
    if args.research_dir and not __package__:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    check(args.site, args.research_dir, args.months)
