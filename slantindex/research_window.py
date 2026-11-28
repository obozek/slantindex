"""Summarize observed SQLite credits and measure the gap to publication."""
import argparse
import csv
import sys
from collections import defaultdict
from datetime import date, timedelta
from fractions import Fraction
import json
from pathlib import Path
import sqlite3
from contextlib import closing

from .analysis import MIN_COVERAGE, contributions, measure, window_rows
from .archive import snapshot
from .editorial import AXES, FILTERS, catalog, require
from .schedule import STATION, day_bounds, timestamp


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
