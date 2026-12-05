"""Summarize observed SQLite credits and measure the gap to publication."""
import argparse
import csv
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from fractions import Fraction
import json
from math import isclose, isfinite
from urllib.parse import urlsplit
from pathlib import Path
import sqlite3
from contextlib import closing

from .analysis import MIN_COVERAGE, contributions, measure, window_rows
from .archive import snapshot
from .broadcasts import RECORDING_HOSTS
from .editorial import AXES, FILTERS, catalog, require
from .schedule import PRAGUE, STATION, day_bounds, source_url, timestamp


def projected_rows(rows, records):
    """Apply only unambiguous institutional candidates to a private what-if calculation."""
    reviews = defaultdict(list)
    for review in records["assessment"].values():
        subject = review["subject"]
        if records["entity"][subject]["type"] in ("institution", "party"):
            reviews[subject, review["axis"]].append(review)
    projected = []
    for row in rows:
        axes = row["axes"].copy()
        made = records["episode"][row["episode"]]["made"]
        for axis, applied in axes.items():
            if applied["assessment"] or not made or applied["subject"] != row["represents"]:
                continue
            current = [r for r in reviews.get((applied["subject"], axis), ())
                       if r["since"] <= made and (not r["until"] or made < r["until"])]
            pending = [r for r in current if r["decision"] == "pending" and r["status"] == "scored"
                       and all((r.get("evidence") or {}).get(k) for k in ("author", "date", "quote", "url"))]
            if len(pending) == 1 and not any(r["decision"] == "approved" for r in current):
                r = pending[0]
                axes[axis] = {**applied, "assessment": r["id"], "score": r["score"], "status": "scored"}
        projected.append({**row, "axes": axes})
    return projected


def counts(rows):
    return dict(guests=len({r["person"] for r in rows}), episodes=len({r["episode"] for r in rows}),
                airings=len({r["airing"] for r in rows}), minutes=float(sum(r["seconds"] for r in rows)/60))


def axis_totals(rows, axis):
    m = measure(rows, axis)
    scored = sum(m["bins"].values(), Fraction())
    return dict(scoredMinutes=float(scored/60), scoredGuests=m["guests"], firstAppearances=m["appearances"],
                coverage=float(m["coverage"]) if m["coverage"] is not None else None,
                missingMinutes=float(max(0, MIN_COVERAGE*m["total"]-scored)/60))


def summarize_db(db, end):
    first = end - timedelta(days=29)
    mode = db.execute("SELECT mode FROM collection").fetchone()
    require(mode and mode[0] == "observed", "An observed editorial collection is required")
    days = snapshot(db, first, end)["days"]
    records = catalog(db)
    rows = window_rows(contributions(records, STATION), day_bounds(first)[0], day_bounds(end)[1],
                       FILTERS["externi"])
    proposed = projected_rows(rows, records)
    shows = defaultdict(list)
    for row in rows:
        shows[records["show"][row["show"]]["name"]].append(row)
    represented = defaultdict(Fraction)
    for row in rows:
        if row["represents"]:
            represented[records["entity"][row["represents"]]["name"]] += row["seconds"]
    return dict(station=STATION, first=str(first), last=str(end),
                archiveCounts=[[d["date"], d["slots"], d["coveredSeconds"], d["repeatSlots"],
                                d["unknownRepeatSlots"], d["missingShowId"]] for d in days if d["available"]],
                scheduleDays=sum(d["available"] for d in days),
                scheduleSlots=sum(d.get("slots", 0) or 0 for d in days),
                **counts(rows), representedMinutes=float(sum(r["seconds"] for r in rows if r["represents"])/60),
                organizationMinutes={name: float(seconds/60) for name, seconds in sorted(represented.items())},
                shows={name: counts(group) for name, group in sorted(shows.items())},
                approved={axis: axis_totals(rows, axis) for axis in AXES},
                includingProposals={axis: axis_totals(proposed, axis) for axis in AXES})


def write_airings(db, end, output):
    """Export broadcast evidence without identifying or rating individual guests."""
    mode = db.execute("SELECT mode FROM collection").fetchone()
    require(mode and mode[0] == "observed", "An observed editorial collection is required")
    first = end - timedelta(days=29)
    lower, upper = day_bounds(first)[0], day_bounds(end)[1]
    records = catalog(db)
    external = defaultdict(list)
    for row in window_rows(contributions(records, STATION), lower, upper, FILTERS["externi"]):
        external[row["airing"]].append(row)
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(("show", "episode", "airing", "start", "end", "kind", "external_guests",
                     "external_minutes", "episode_source", "schedule_source"))
    for air in sorted(records["airing"].values(), key=lambda a: (a["start"], a["id"])):
        if air["station"] != STATION or timestamp(air["end"]) <= lower or timestamp(air["start"]) >= upper:
            continue
        ep = records["episode"][air["episode"]]
        rows = external[air["id"]]
        writer.writerow((records["show"][ep["show"]]["name"], ep["id"], air["id"], air["start"],
                         air["end"], air["kind"], len(rows), float(sum(r["seconds"] for r in rows)/60),
                         ep["source"], air["source"]))


def public_airtime(audit, directory, broadcasts):
    """Join publishable timing evidence to the recording catalogue without exposing names."""
    if audit is None:
        return []
    slots = {(ep["source"], timestamp(slot["start"])): (ep["show"], slot)
             for ep in broadcasts for slot in ep["slots"]}
    first, last = (date.fromisoformat(audit[k]) for k in ("first", "last"))
    lower, upper = day_bounds(first)[0], day_bounds(last)[1]
    timings = []
    seen = set()
    seen_airings = set()
    with (directory / "airtime" / f"{last}.csv").open() as file:
        for row in csv.DictReader(file):
            start, end = timestamp(row["start"]), timestamp(row["end"])
            seconds = min(upper, end) - max(lower, start)
            day = datetime.fromtimestamp(start, PRAGUE).date()
            recording, schedule = row["episode_source"], row["schedule_source"]
            source = urlsplit(recording)
            guests, minutes = int(row["external_guests"]), float(row["external_minutes"])
            key = recording, start
            require(seconds > 0 and schedule == source_url(day) and
                    source.scheme == "https" and source.netloc in RECORDING_HOSTS and
                    key not in seen and row["airing"] not in seen_airings,
                    f"Invalid or duplicate evidence for {row['airing']}")
            require(isfinite(minutes) and 0 <= minutes <= seconds / 60 + 1e-8
                    and guests >= 0 and (guests > 0 or minutes == 0),
                    f"Invalid external minutes or guest count for {row['airing']}")
            seen.add(key)
            seen_airings.add(row["airing"])
            match = slots.get(key)
            if match:
                title, slot = match
                require(title == row["show"] and timestamp(slot["end"]) == end and slot["source"] == schedule,
                        f"Recording catalogue disagrees with timing evidence for {row['airing']}")
            timings.append(dict(show=row["show"], start=row["start"], end=row["end"], minutes=minutes,
                                externalGuests=guests, slotId=match[1]["id"] if match else None,
                                recording=recording, schedule=schedule, kind=row.get("kind") or "unknown"))
            require(timings[-1]["kind"] in ("first", "repeat", "unknown"), "Invalid audited transmission kind")
    grouped = defaultdict(list)
    for row in timings:
        if row["externalGuests"]:
            grouped[row["show"]].append(row)

    def reconcile(rows, totals, label):
        require(len(rows) == totals["airings"] and len({r["recording"] for r in rows}) == totals["episodes"]
                and isclose(sum(r["minutes"] for r in rows), totals["minutes"], rel_tol=1e-10, abs_tol=1e-6),
                f"Broadcast evidence disagrees with research totals for {label}")

    reconcile([r for r in timings if r["externalGuests"]], audit, "station")
    require(grouped.keys() == audit["shows"].keys(), "Programmes differ from the airtime audit")
    for title, rows in grouped.items():
        reconcile(rows, audit["shows"][title], title)
    return timings


def programme_inventory(audit, directory, broadcasts, timings, schedule):
    """Preserve the titles used in the daily schedule, including unmatched programmes."""
    if audit is None:
        return None
    path = directory / "programy" / (audit["last"] + ".csv")
    if schedule is not None:
        matched = {slot["id"] for episode in broadcasts for slot in episode["slots"]}
        credited = {r["slotId"] for r in timings if r["externalGuests"]}
        counts = {}
        for day, slots in schedule.items():
            for slot in slots:
                if datetime.fromtimestamp(timestamp(slot["start"]), PRAGUE).date().isoformat() != day:
                    continue
                row = counts.setdefault(slot["title"], dict(scheduled=0, matched=0, withExternal=0))
                row["scheduled"] += 1
                row["matched"] += int(slot["id"] in matched)
                row["withExternal"] += int(slot["id"] in credited)
        if not path.exists():
            return dict(sorted(counts.items(), key=lambda entry: (-entry[1]["scheduled"], entry[0])))
    elif not path.exists():
        return None
    inventory = {}
    with path.open() as file:
        for row in csv.DictReader(file):
            title = row["schedule_title"].strip()
            scheduled, matched, external = (int(row[key]) for key in (
                "scheduled_slots", "matched_recording", "credited_external_airings"))
            require(title and title not in inventory and 0 <= external <= matched <= scheduled,
                    f"Invalid schedule inventory for {title}")
            inventory[title] = dict(scheduled=scheduled, matched=matched, withExternal=external)
    if schedule is not None:
        require(inventory == counts, "Reviewed title inventory disagrees with individual schedule slots")
    for key, expected in (("scheduled", audit["scheduleSlots"]),
                          ("matched", sum(len(ep["slots"]) for ep in broadcasts)),
                          ("withExternal", audit["airings"])):
        require(sum(r[key] for r in inventory.values()) == expected, f"Schedule inventory disagrees on {key}")
    require(all(row["slotId"] is not None for row in timings) and
            len(timings) == sum(r["matched"] for r in inventory.values()),
            "The programme inventory needs timing evidence for each matched slot")
    return inventory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--to", type=date.fromisoformat, required=True)
    parser.add_argument("--format", choices=("summary", "airings"), default="summary")
    args = parser.parse_args()
    with closing(sqlite3.connect(args.db.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        if args.format == "airings":
            write_airings(db, args.to, sys.stdout)
            return
        summary = summarize_db(db, args.to)
    print(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
