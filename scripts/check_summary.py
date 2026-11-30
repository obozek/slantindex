"""Compare the small public snapshot with its rendered release in either mode."""
import argparse
from contextlib import closing
from datetime import date
import json
from hashlib import sha256
import re
import sqlite3
import sys
from pathlib import Path

from verify_release import verify, verify_summary


def check(root, research_dir=None, months=None):
    body = (root / "data.json").read_bytes()
    release = json.loads(body)
    summary = json.loads((root / "summary.json").read_bytes())
    result = verify(release)
    verify_summary(release, {**result, "dataSha256": sha256(body).hexdigest()}, summary)
    assert (root / "verify_release.py").read_bytes() == Path(__file__).with_name("verify_release.py").read_bytes()
    audit = release["researchWindow"]
    guide = (root / "llms.txt").read_text()
    assert release["first"] in guide and release["last"] in guide
    assert ("Modelová ukázka" in guide) == (release["mode"] == "demo")
    for url in re.findall(r"\]\((/[^)]+)\)", guide):
        path = root / url.lstrip("/")
        assert (path / "index.html" if url.endswith("/") else path).is_file(), url
    expected_slots = {s["id"]: (s, ep) for ep in release["broadcasts"] for s in ep["slots"]}
    timings = {r["slotId"]: r for r in release["airtime"] if r["slotId"] is not None}
    seen = set()
    for day in release["days"]:
        day_file = root / "den" / (day["date"] + ".json")
        if release["mode"] == "demo":
            assert not day_file.exists(), day_file
            continue
        packet = json.loads(day_file.read_bytes())
        assert packet["entries"] == (release.get("scheduleEntries") or {}).get(day["date"])
        assert packet["excerpts"] == [item for item in release["excerpts"] if item["date"] == day["date"]]
        assert packet["stationCues"] == [hour for hour in release["stationCues"]
                                         if hour["schedule"] == day["source"]]
        assert packet["schedule"] == day and packet["date"] == day["date"]
        assert packet["mode"] == release["mode"] and packet["station"] == release["station"]
        assert packet["timeZone"] == "Europe/Prague"
        for row in packet["airings"]:
            key = row["id"]
            slot, ep = expected_slots[key]
            assert key not in seen
            seen.add(key)
            assert all(row[k] == slot[k] for k in ("start", "end", "repeat"))
            assert all(row[k] == ep[k] for k in ("show", "topic", "organizations"))
            assert row["creditSource"] == ep.get("creditSource")
            assert (row["recording"], row["schedule"]) == (ep["source"], slot["source"])
            assert (row["estimatedMinutes"], row["externalGuests"]) == (
                timings.get(key, {}).get("minutes"), timings.get(key, {}).get("externalGuests"))
            assert slot["source"].endswith("/" + day["date"].replace("-", "/") + "/plus.json")
    assert seen == expected_slots.keys(), "Daily packets differ from the full catalogue"
    for key, extra in release.get("additionalSchedules", {}).items():
        packet = json.loads((root / "den" / (key + ".json")).read_bytes())
        assert (root / "den" / key / "index.html").is_file()
        assert packet["outsideWindow"] and packet["date"] == key and packet["mode"] == "observed"
        assert all(packet[field] == extra[field] for field in ("schedule", "entries", "airings"))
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
        extra = release.get("additionalSchedules", {})
        assert db.execute("SELECT * FROM additional_day ORDER BY date").fetchall() == sorted(
            (day, s["source"], s["slots"], s["repeatSlots"], s["unknownRepeatSlots"], s["missingShowId"],
             s["coveredSeconds"], s["secondsInDay"]) for day, packet in extra.items() for s in [packet["schedule"]])
        assert db.execute("SELECT * FROM additional_schedule_entry ORDER BY day,id").fetchall() == sorted(
            (day, r["id"], r["start"], r["end"], r["title"], r["showId"], r["repeat"])
            for day, packet in extra.items() for r in packet["entries"])
        matches = db.execute("SELECT * FROM additional_recording_match ORDER BY day,id").fetchall()
        assert [(*row[:-1], json.loads(row[-1])) for row in matches] == sorted(
            (day, r["id"], r["recording"], r["show"], r["topic"], r["creditSource"], r["organizations"])
            for day, packet in extra.items() for r in packet["airings"])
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
        matches = [(slot, i, part, a, b) for slot, i, w in windows
                   for part, (a, b) in enumerate(w.get("matchedReferenceWindows", []), 1)]
        assert sorted(matches) == db.execute("SELECT * FROM interview_match ORDER BY airing,ordinal,part").fetchall()
        sources = [(slot, i, w["aircheck"]["url"], w["aircheck"]["sha256"]) for slot, i, w in windows if "aircheck" in w]
        assert sorted(sources) == db.execute("SELECT * FROM interview_aircheck ORDER BY airing,ordinal").fetchall()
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
        assert db.execute("SELECT count(*) FROM schedule_entry").fetchone()[0] == sum(
            len(rows) for rows in (release.get("scheduleEntries") or {}).values())
        if audit:
            assert db.execute("SELECT count(*) FROM airtime WHERE external_guests > 0").fetchone()[0] == audit["airings"]
            assert dict(db.execute("SELECT schedule_title, with_external FROM programme_inventory")) == {
                k: v["withExternal"] for k, v in (release["programmeInventory"] or {}).items()}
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
        for field in ("broadcasts", "excerpts", "stationCues", "researchWindow", "airtime", "institutions", "positionSources",
                      "scheduleEntries", "programmeInventory", "additionalSchedules"):
            if rebuilt.get(field) != release.get(field):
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
