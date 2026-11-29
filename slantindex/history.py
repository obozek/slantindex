"""Import completed Prague schedule days and retain the source of each monthly row."""
import argparse
from contextlib import closing
from datetime import date, datetime, timedelta
import http.client
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
from time import sleep
from urllib.error import HTTPError

from .retrieval import refresh
from .archive import COUNT_FIELDS, archive_day, connect, dates, snapshot
from .schedule import PRAGUE, STATION, source_url

def months(first, last):
    while last >= first:
        start = max(first, last.replace(day=1))
        yield start, last
        last = start - timedelta(days=1)


def write_month(db, start, end, directory):
    if (start.year, start.month) != (end.year, end.month):
        raise ValueError("Monthly archive range crosses a month boundary")
    directory.mkdir(parents=True, exist_ok=True)
    # Independent import databases can feed the same monthly output. Lock the
    # destination across the snapshot, read/merge and atomic replacement.
    with closing(sqlite3.connect(directory / ".archive-writer.sqlite")) as lock:
        lock.execute("BEGIN IMMEDIATE")
        return _write_month(db, start, end, directory)


def _write_month(db, start, end, directory):
    result = {}
    for day in snapshot(db, start, end)["days"]:
        if not day["available"]:
            continue
        if day["source"] != source_url(date.fromisoformat(day["date"])):
            raise ValueError(f"Unverified schedule source for {day['date']}")
        result[day["date"]] = {"source": day["source"], "counts": [day[key] for key in COUNT_FIELDS]}
    if not result:
        return result
    path = directory / f"{start:%Y-%m}.json"
    existing = json.loads(path.read_text()) if path.exists() else {}
    existing.update(result)
    for key, row in existing.items():
        archive_day(path.stem, key, row)
    with tempfile.TemporaryDirectory(dir=directory) as work:
        staged = Path(work) / path.name
        with staged.open("w") as file:
            json.dump(existing, file, sort_keys=True, indent=2)
            file.write("\n")
        staged.replace(path)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from", dest="first", required=True, type=date.fromisoformat)
    parser.add_argument("--to", dest="last", required=True, type=date.fromisoformat)
    parser.add_argument("--db", type=Path, default=Path("build/slantindex.sqlite"))
    parser.add_argument("--out", type=Path, default=Path("data/archive"))
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    if args.first > args.last or args.last >= datetime.now(PRAGUE).date():
        parser.error("Choose an inclusive range of completed Prague days")
    args.db.parent.mkdir(parents=True, exist_ok=True)
    failed = False
    with closing(connect(args.db)) as db:
        for start, end in months(args.first, args.last):
            for day in dates(start, end):
                url = source_url(day)
                if not args.refresh and db.execute(
                    "SELECT 1 FROM schedule_day WHERE station=? AND day=? AND source_url=?",
                    (STATION, day.isoformat(), url),
                ).fetchone():
                    continue
                try:
                    refresh(db, day)
                except HTTPError as exc:
                    if exc.code == 429 or exc.headers.get("Retry-After"):
                        write_month(db, start, end, args.out)
                        print(f"Rate limited on {day}. Retry after {exc.headers.get('Retry-After', 'a later run')}.",
                              file=sys.stderr)
                        return 1
                    failed = True
                    print(f"Missing {day} (HTTP {exc.code})", file=sys.stderr)
                except (ValueError, OSError, KeyError, TypeError, http.client.HTTPException) as exc:
                    failed = True
                    print(f"Unusable {day}: {exc}", file=sys.stderr)
                sleep(0.25)
            result = write_month(db, start, end, args.out)
            print(f"{start} to {end}: {len(result)} retained days", flush=True)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
