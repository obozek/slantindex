"""Build a queryable SQLite copy of the datasets in the public station snapshot."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile


SCHEMA = """
CREATE TABLE edition(version INTEGER NOT NULL, mode TEXT NOT NULL, station TEXT NOT NULL,
                     first TEXT NOT NULL, last TEXT NOT NULL);
CREATE TABLE day(date TEXT PRIMARY KEY, available INTEGER NOT NULL, slots INTEGER, source TEXT);
CREATE TABLE schedule_entry(day TEXT NOT NULL REFERENCES day(date), id INTEGER NOT NULL,
                            start TEXT NOT NULL, end TEXT NOT NULL, title TEXT NOT NULL,
                            show_id INTEGER, repeat INTEGER, PRIMARY KEY(day, id));
CREATE TABLE additional_day(date TEXT PRIMARY KEY, source TEXT NOT NULL, slots INTEGER NOT NULL,
                            repeat_slots INTEGER NOT NULL, unknown_repeat_slots INTEGER NOT NULL,
                            missing_show_id INTEGER NOT NULL, covered_seconds INTEGER NOT NULL, seconds_in_day INTEGER NOT NULL);
CREATE TABLE additional_schedule_entry(day TEXT NOT NULL REFERENCES additional_day(date), id INTEGER NOT NULL,
                            start TEXT NOT NULL, end TEXT NOT NULL, title TEXT NOT NULL,
                            show_id INTEGER, repeat INTEGER, PRIMARY KEY(day, id));
CREATE TABLE additional_recording_match(day TEXT NOT NULL, id INTEGER NOT NULL, recording TEXT NOT NULL,
                            show TEXT NOT NULL, topic TEXT NOT NULL, credit_source TEXT, organizations_json TEXT NOT NULL,
                            PRIMARY KEY(day, id), FOREIGN KEY(day,id) REFERENCES additional_schedule_entry(day,id));
CREATE TABLE recording(source TEXT PRIMARY KEY, show TEXT NOT NULL, published TEXT NOT NULL, topic TEXT NOT NULL, credit_source TEXT,
                       listed_guest_count INTEGER CHECK(listed_guest_count >= 0));
CREATE TABLE airing(id INTEGER PRIMARY KEY, recording TEXT NOT NULL REFERENCES recording(source),
                    start TEXT NOT NULL, end TEXT NOT NULL, repeat INTEGER NOT NULL, schedule TEXT NOT NULL);
CREATE TABLE station_hour(slot_id INTEGER PRIMARY KEY, show TEXT NOT NULL, start TEXT NOT NULL, schedule TEXT NOT NULL,
                          audio TEXT NOT NULL, audio_sha256 TEXT NOT NULL);
CREATE TABLE station_cue(slot_id INTEGER NOT NULL REFERENCES station_hour(slot_id), ordinal INTEGER NOT NULL,
                         kind TEXT NOT NULL, intro_start INTEGER NOT NULL, intro_end INTEGER NOT NULL,
                         exit_start INTEGER NOT NULL, exit_end INTEGER NOT NULL, PRIMARY KEY(slot_id,ordinal));
CREATE TABLE excerpt(source TEXT PRIMARY KEY, show TEXT NOT NULL, date TEXT NOT NULL, slot_id INTEGER NOT NULL,
                     start TEXT NOT NULL, schedule TEXT NOT NULL, audio TEXT NOT NULL, sha256 TEXT NOT NULL,
                     aircheck TEXT NOT NULL, aircheck_sha256 TEXT NOT NULL);
CREATE TABLE excerpt_aircheck_interval(excerpt TEXT NOT NULL, segment INTEGER NOT NULL,
  start_second REAL NOT NULL, end_second REAL NOT NULL, slot_id INTEGER NOT NULL, audio TEXT NOT NULL, sha256 TEXT NOT NULL, PRIMARY KEY(excerpt,segment,start_second),
  FOREIGN KEY(excerpt,segment) REFERENCES excerpt_segment(excerpt,ordinal));
CREATE TABLE excerpt_segment(excerpt TEXT NOT NULL REFERENCES excerpt(source), ordinal INTEGER NOT NULL,
                             kind TEXT NOT NULL, intro_start INTEGER NOT NULL, intro_end INTEGER NOT NULL,
                             exit_start INTEGER NOT NULL, exit_end INTEGER NOT NULL, core_seconds INTEGER NOT NULL,
                             PRIMARY KEY(excerpt, ordinal));
CREATE TABLE interview_cue(airing INTEGER NOT NULL REFERENCES airing(id), ordinal INTEGER NOT NULL,
                           audio TEXT NOT NULL, audio_sha256 TEXT NOT NULL, intro_start INTEGER NOT NULL,
                           intro_end INTEGER NOT NULL, exit_start INTEGER NOT NULL, exit_end INTEGER NOT NULL,
                           PRIMARY KEY(airing, ordinal));
CREATE TABLE interview_role(airing INTEGER NOT NULL, ordinal INTEGER NOT NULL, role TEXT NOT NULL,
                            PRIMARY KEY(airing,ordinal,role), FOREIGN KEY(airing,ordinal) REFERENCES interview_cue(airing,ordinal));
CREATE TABLE interview_insert(airing INTEGER NOT NULL, ordinal INTEGER NOT NULL, start_second INTEGER NOT NULL,
                            end_second INTEGER NOT NULL, PRIMARY KEY(airing,ordinal,start_second),
                            FOREIGN KEY(airing,ordinal) REFERENCES interview_cue(airing,ordinal));
CREATE TABLE interview_measurement(airing INTEGER NOT NULL, ordinal INTEGER NOT NULL, verified_core_seconds INTEGER NOT NULL,
                            PRIMARY KEY(airing,ordinal), FOREIGN KEY(airing,ordinal) REFERENCES interview_cue(airing,ordinal));
CREATE TABLE interview_match(airing INTEGER NOT NULL, ordinal INTEGER NOT NULL, part INTEGER NOT NULL,
                            start_second INTEGER NOT NULL, end_second INTEGER NOT NULL,
                            PRIMARY KEY(airing,ordinal,part),
                            FOREIGN KEY(airing,ordinal) REFERENCES interview_cue(airing,ordinal));
CREATE TABLE interview_aircheck(airing INTEGER NOT NULL, ordinal INTEGER NOT NULL, audio TEXT NOT NULL,
                            sha256 TEXT NOT NULL, PRIMARY KEY(airing,ordinal),
                            FOREIGN KEY(airing,ordinal) REFERENCES interview_cue(airing,ordinal));
CREATE TABLE clip(recording TEXT NOT NULL REFERENCES recording(source), source TEXT NOT NULL,
                  topic TEXT NOT NULL, archive_seconds INTEGER NOT NULL CHECK(archive_seconds > 0),
                  PRIMARY KEY(recording, source));
CREATE TABLE clip_author_role(recording TEXT NOT NULL, source TEXT NOT NULL, role TEXT NOT NULL, evidence TEXT NOT NULL,
                              PRIMARY KEY(recording, source), FOREIGN KEY(recording, source) REFERENCES clip(recording, source));
CREATE TABLE clip_announcement_conflict(recording TEXT NOT NULL, source TEXT NOT NULL, announced_topic TEXT NOT NULL,
    intro_start INTEGER NOT NULL, intro_end INTEGER NOT NULL, exit_start INTEGER NOT NULL, exit_end INTEGER NOT NULL,
    content_start INTEGER NOT NULL, content_end INTEGER NOT NULL,
    PRIMARY KEY(recording, source), FOREIGN KEY(recording, source) REFERENCES clip(recording, source));
CREATE TABLE clip_interval(recording TEXT NOT NULL, source TEXT NOT NULL, start_second REAL NOT NULL, end_second REAL NOT NULL,
                           PRIMARY KEY(recording, source, start_second),
                           FOREIGN KEY(recording, source) REFERENCES clip(recording,source));
CREATE TABLE clip_credit(recording TEXT NOT NULL, source TEXT NOT NULL, ordinal INTEGER NOT NULL, kind TEXT NOT NULL,
                         start_second INTEGER NOT NULL, end_second INTEGER NOT NULL, audio TEXT NOT NULL, sha256 TEXT NOT NULL,
                         PRIMARY KEY(recording, source, ordinal), FOREIGN KEY(recording, source) REFERENCES clip(recording,source));
CREATE TABLE affiliation(recording TEXT NOT NULL REFERENCES recording(source), organization TEXT NOT NULL,
                         PRIMARY KEY(recording, organization));
CREATE TABLE airtime(recording TEXT NOT NULL, show TEXT NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL,
                     minutes REAL NOT NULL CHECK(minutes >= 0), schedule TEXT NOT NULL,
                     slot_id INTEGER UNIQUE REFERENCES airing(id), external_guests INTEGER CHECK(external_guests >= 0),
                     PRIMARY KEY(start, recording));
CREATE TABLE programme_inventory(schedule_title TEXT PRIMARY KEY, scheduled INTEGER NOT NULL,
                                matched INTEGER NOT NULL, with_external INTEGER NOT NULL);
CREATE TABLE axis(name TEXT PRIMARY KEY, score REAL CHECK(score BETWEEN -2 AND 2),
                  coverage REAL CHECK(coverage BETWEEN 0 AND 1), reasons_json TEXT NOT NULL);
CREATE TABLE public_assessment(id TEXT PRIMARY KEY, subject TEXT NOT NULL, axis TEXT NOT NULL, document TEXT NOT NULL);
CREATE TABLE historical_assessment(id TEXT PRIMARY KEY, subject TEXT NOT NULL, axis TEXT NOT NULL, document TEXT NOT NULL);
CREATE TABLE reviewed_edition(source TEXT PRIMARY KEY, matched_recording TEXT REFERENCES recording(source),
                              published TEXT NOT NULL, show TEXT NOT NULL, topic TEXT NOT NULL, credit_source TEXT NOT NULL,
                              CHECK(matched_recording IS NULL OR matched_recording = source));
CREATE TABLE reviewed_programme_candidate(recording TEXT NOT NULL REFERENCES reviewed_edition(source),
    day TEXT NOT NULL, slot INTEGER NOT NULL, quote TEXT NOT NULL, PRIMARY KEY(recording,slot),
    FOREIGN KEY(day,slot) REFERENCES schedule_entry(day,id));
CREATE TABLE reviewed_appearance(recording TEXT NOT NULL REFERENCES reviewed_edition(source), person TEXT NOT NULL,
                                 axis TEXT NOT NULL, assessment TEXT REFERENCES public_assessment(id),
                                 document TEXT NOT NULL, PRIMARY KEY(recording,person,axis));
CREATE TABLE sample(guests INTEGER NOT NULL, recordings INTEGER NOT NULL, airings INTEGER NOT NULL,
                    estimated_minutes REAL NOT NULL);
CREATE TABLE show_sample(show TEXT PRIMARY KEY, guests INTEGER NOT NULL, recordings INTEGER NOT NULL,
                         airings INTEGER NOT NULL, estimated_minutes REAL NOT NULL);
CREATE TABLE organization_minutes(organization TEXT PRIMARY KEY, estimated_minutes REAL NOT NULL);
CREATE TABLE research_coverage(axis TEXT NOT NULL REFERENCES axis(name), scenario TEXT NOT NULL,
                               scored_minutes REAL NOT NULL, scored_guests INTEGER NOT NULL,
                               first_appearances INTEGER NOT NULL, coverage REAL, missing_minutes REAL NOT NULL,
                               PRIMARY KEY(axis, scenario));
"""


def populate(db, data):
    if data["version"] != 1 or data["mode"] not in ("observed", "demo"):
        raise ValueError("Unsupported public release")
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript(SCHEMA)
    db.execute("INSERT INTO edition VALUES(?,?,?,?,?)",
               tuple(data[k] for k in ("version", "mode", "station", "first", "last")))
    db.executemany("INSERT INTO day VALUES(?,?,?,?)",
                   [(d["date"], d["available"], d.get("slots"), d["source"]) for d in data["days"]])
    for day, packet in data.get("additionalSchedules", {}).items():
        schedule = packet["schedule"]
        db.execute("INSERT INTO additional_day VALUES(?,?,?,?,?,?,?,?)",
                   (day, schedule["source"], schedule["slots"], schedule["repeatSlots"], schedule["unknownRepeatSlots"],
                    schedule["missingShowId"], schedule["coveredSeconds"], schedule["secondsInDay"]))
        db.executemany("INSERT INTO additional_schedule_entry VALUES(?,?,?,?,?,?,?)",
                       [(day, s["id"], s["start"], s["end"], s["title"], s["showId"], s["repeat"])
                        for s in packet["entries"]])
        db.executemany("INSERT INTO additional_recording_match VALUES(?,?,?,?,?,?,?)",
                       [(day, r["id"], r["recording"], r["show"], r["topic"], r["creditSource"],
                         json.dumps(r["organizations"], ensure_ascii=False)) for r in packet["airings"]])
    for hour in data.get("stationCues", []):
        db.execute("INSERT INTO station_hour VALUES(?,?,?,?,?,?)", (
            hour["slotId"], hour["show"], hour["start"], hour["schedule"],
            hour["audio"]["url"], hour["audio"]["sha256"]))
        db.executemany("INSERT INTO station_cue VALUES(?,?,?,?,?,?,?)", [
            (hour["slotId"], ordinal, cue["kind"], *cue["intro"], *cue["exit"])
            for ordinal, cue in enumerate(hour["segments"], 1)])
    db.executemany("INSERT INTO schedule_entry VALUES(?,?,?,?,?,?,?)", [
        (day, row["id"], row["start"], row["end"], row["title"], row["showId"], row["repeat"])
        for day, rows in (data.get("scheduleEntries") or {}).items() for row in rows])
    for ep in data["broadcasts"]:
        db.execute("INSERT INTO recording VALUES(?,?,?,?,?,?)",
                   (ep["source"], ep["show"], ep["date"], ep["topic"], ep.get("creditSource"), ep.get("listedGuestCount")))
        db.executemany("INSERT INTO airing VALUES(?,?,?,?,?,?)",
                       [(s["id"], ep["source"], s["start"], s["end"], s["repeat"], s["source"]) for s in ep["slots"]])
        for slot in ep["slots"]:
            cues = slot.get("interviewCues")
            if cues:
                db.executemany("INSERT INTO interview_cue VALUES(?,?,?,?,?,?,?,?)", [
                    (slot["id"], i, pair.get("recording", {}).get("url", cues["audio"]),
                     pair.get("recording", {}).get("sha256", cues["sha256"]), *pair["intro"], *pair["exit"])
                    for i, pair in enumerate(cues["windows"], 1)])
                db.executemany("INSERT INTO interview_role VALUES(?,?,?)", [
                    (slot["id"], i, role) for i, pair in enumerate(cues["windows"], 1) for role in pair.get("roles", [])])
                db.executemany("INSERT INTO interview_insert VALUES(?,?,?,?)", [
                    (slot["id"], i, a, b) for i, pair in enumerate(cues["windows"], 1)
                    for a, b in pair.get("recordedInsertWindows", [])])
                db.executemany("INSERT INTO interview_match VALUES(?,?,?,?,?)", [
                    (slot["id"], i, part, a, b) for i, pair in enumerate(cues["windows"], 1)
                    for part, (a, b) in enumerate(pair.get("matchedReferenceWindows", []), 1)])
                db.executemany("INSERT INTO interview_aircheck VALUES(?,?,?,?)", [
                    (slot["id"], i, pair["aircheck"]["url"], pair["aircheck"]["sha256"])
                    for i, pair in enumerate(cues["windows"], 1) if "aircheck" in pair])
                db.executemany("INSERT INTO interview_measurement VALUES(?,?,?)", [
                    (slot["id"], i, pair["verifiedCoreSeconds"]) for i, pair in enumerate(cues["windows"], 1)
                    if "verifiedCoreSeconds" in pair])
        db.executemany("INSERT INTO clip VALUES(?,?,?,?)", [
            (ep["source"], clip["source"], clip["topic"], clip["archiveSeconds"]) for clip in ep.get("clips", [])])
        for clip in ep.get("clips", []):
            if "announcementConflict" in clip:
                c = clip["announcementConflict"]
                db.execute("INSERT INTO clip_announcement_conflict VALUES(?,?,?,?,?,?,?,?,?)",
                           (ep["source"], clip["source"], c["announcedTopic"], *c["intro"], *c["exit"], *c["content"]))
            if "authorRole" in clip:
                db.execute("INSERT INTO clip_author_role VALUES(?,?,?,?)",
                           (ep["source"], clip["source"], clip["authorRole"]["role"], clip["authorRole"]["source"]))
            db.executemany("INSERT INTO clip_interval VALUES(?,?,?,?)", [
                (ep["source"], clip["source"], *w) for w in clip.get("editionWindows", [])])
            db.executemany("INSERT INTO clip_credit VALUES(?,?,?,?,?,?,?,?)", [
                (ep["source"], clip["source"], i, cue["kind"], *cue["window"], ep["creditAudio"]["url"],
                 ep["creditAudio"]["sha256"]) for i, cue in enumerate(clip.get("creditCues", []), 1)])
        db.executemany("INSERT INTO affiliation VALUES(?,?)", [(ep["source"], org) for org in ep["organizations"]])
    for clip in data.get("excerpts", []):
        db.execute("INSERT INTO excerpt VALUES(?,?,?,?,?,?,?,?,?,?)", (
            clip["source"], clip["show"], clip["date"], clip["slotId"], clip["start"], clip["schedule"],
            clip["audio"]["url"], clip["audio"]["sha256"], clip["aircheck"]["url"], clip["aircheck"]["sha256"]))
        db.executemany("INSERT INTO excerpt_segment VALUES(?,?,?,?,?,?,?,?)", [
            (clip["source"], i, s["kind"], *s["intro"], *s["exit"], s["coreSeconds"])
            for i, s in enumerate(clip["segments"], 1)])
        db.executemany("INSERT INTO excerpt_aircheck_interval VALUES(?,?,?,?,?,?,?)", [
            (clip["source"], i, start, end, segment.get("aircheck", {}).get("slotId", clip["slotId"]),
             segment.get("aircheck", clip["aircheck"])["url"], segment.get("aircheck", clip["aircheck"])["sha256"])
            for i, segment in enumerate(clip["segments"], 1) for start, end in segment.get("aircheckWindows", [])])
    db.executemany("INSERT INTO airtime VALUES(?,?,?,?,?,?,?,?)",
                   [(r["recording"], r["show"], r["start"], r["end"], r["minutes"], r["schedule"],
                     r.get("slotId"), r.get("externalGuests")) for r in data["airtime"]])
    db.executemany("INSERT INTO programme_inventory VALUES(?,?,?,?)",
                   [(title, row["scheduled"], row["matched"], row["withExternal"])
                    for title, row in (data.get("programmeInventory") or {}).items()])
    for key, weights in data["views"]["prehled"]["filters"]["externi"]["summary"]["axes"].items():
        m = weights["time"]
        db.execute("INSERT INTO axis VALUES(?,?,?,?)", (key, m["index"], m["coverage"], json.dumps(m["reasons"])))
    audit = data["researchWindow"]
    reviews = audit or data.get("textReviews", {})
    decisions = reviews.get("decisions", [])
    reviewed_sources = {decision["recording"] for decision in decisions}
    for catalogue, matched in ((data["broadcasts"], True), (reviews.get("unmatchedEditions", []), False)):
        db.executemany("INSERT INTO reviewed_edition VALUES(?,?,?,?,?,?)", [
            (ep["source"], ep["source"] if matched else None, ep["date"], ep["show"], ep["topic"], ep["creditSource"])
            for ep in catalogue if ep["source"] in reviewed_sources])
    db.executemany("INSERT INTO reviewed_programme_candidate VALUES(?,?,?,?)", [
        (ep["source"], ep["date"], candidate["id"], candidate["quote"])
        for ep in reviews.get("unmatchedEditions", []) if ep["source"] in reviewed_sources
        for candidate in ep.get("programmeCandidates", [])])
    for table, field in (("public_assessment", "assessments"), ("historical_assessment", "historicalAssessments")):
        db.executemany(f"INSERT INTO {table} VALUES(?,?,?,?)", [
            (key, review["subject"], review["axis"], json.dumps(review, ensure_ascii=False))
            for key, review in reviews.get(field, {}).items()])
    for decision in decisions:
        db.execute("INSERT INTO reviewed_appearance VALUES(?,?,?,?,?)", (decision["recording"], decision["person"],
                   decision["axis"], decision.get("assessment"), json.dumps(decision, ensure_ascii=False)))
    if audit:
        columns = ("guests", "episodes", "airings", "minutes")
        db.execute("INSERT INTO sample VALUES(?,?,?,?)", tuple(audit[k] for k in columns))
        db.executemany("INSERT INTO show_sample VALUES(?,?,?,?,?)", [
            (name, *(show[k] for k in columns)) for name, show in audit["shows"].items()])
        db.executemany("INSERT INTO organization_minutes VALUES(?,?)", audit["organizationMinutes"].items())
        for scenario in ("approved", "includingProposals"):
            for axis, row in audit[scenario].items():
                db.execute("INSERT INTO research_coverage VALUES(?,?,?,?,?,?,?)", (axis, scenario, row["scoredMinutes"],
                           row["scoredGuests"], row["firstAppearances"], row["coverage"], row["missingMinutes"]))


def export(source, target):
    if target.exists() and source.samefile(target):
        raise ValueError("Source JSON and destination must differ")
    data = json.loads(source.read_text())
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        staged = Path(folder) / "public.sqlite"
        with closing(sqlite3.connect(staged)) as db, db:
            populate(db, data)
        os.replace(staged, target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Compiled public data.json")
    parser.add_argument("target", type=Path, help="SQLite file to create or replace")
    args = parser.parse_args()
    export(args.source, args.target)
