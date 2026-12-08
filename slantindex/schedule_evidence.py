"""Keep the public fields of a reviewed set of daily ČRo schedules in a replayable CSV."""
import argparse
import csv
from datetime import date, datetime, timedelta
from pathlib import Path
import tempfile
import json

from .archive import dates
from .broadcasts import observed_broadcasts
from .editorial import require
from .schedule import PRAGUE, covered_seconds, day_bounds, parse_day, source_url, timestamp
from .text_batches import text_batches

FIELDS = ("day", "id", "since", "till", "title", "edition_id", "repetition")


def write_evidence(directory, first, last, target):
    """Publish the whole range atomically. Source files use the original ČRo response shape."""
    with tempfile.TemporaryDirectory(dir=target.parent) as work:
        staged = Path(work) / "schedule.csv"
        with staged.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(FIELDS)
            for day in dates(first, last):
                source = directory / f"{day}.json"
                if target.resolve() == source.resolve() or (target.exists() and source.exists() and target.samefile(source)):
                    raise ValueError("Choose a CSV output distinct from the daily source responses")
                body = source.read_bytes()
                slots = parse_day(body, day)
                raw = {}
                for row in json.loads(body)["data"]:
                    if not isinstance(row["title"], str) or not row["title"].strip():
                        raise ValueError(f"Missing schedule title on {day}")
                    prior = raw.setdefault(row["id"], row)
                    if prior["title"] != row["title"]:
                        raise ValueError(f"Conflicting titles for {row['id']}")
                for slot in slots:
                    row = raw[slot.source_id]
                    writer.writerow((day, slot.source_id, row["since"], row["till"], row["title"],
                                     slot.show_id, {None: "", False: "0", True: "1"}[slot.repeat]))
        staged.replace(target)


def read_projection(path, days):
    result = {day: [] for day in days}
    bounds = {day: day_bounds(date.fromisoformat(day)) for day in result}
    seen = set()
    with path.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError(f"Unexpected schedule columns in {path.name}")
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Incomplete or extra schedule columns in {path.name}")
            day = row["day"]
            if day not in result:
                raise ValueError(f"Unexpected schedule day {day} in {path.name}")
            key = int(row["id"])
            if (day, key) in seen or key <= 0 or not row["title"].strip() or row["repetition"] not in ("", "0", "1"):
                raise ValueError(f"Invalid or duplicate schedule entry {key} on {day}")
            seen.add((day, key))
            lower, upper = bounds[day]
            start, end = timestamp(row["since"]), timestamp(row["till"])
            if end <= start or start >= upper or end <= lower:
                raise ValueError(f"Schedule entry {key} outside {day}")
            result[day].append(dict(id=key, start=row["since"], end=row["till"], title=row["title"],
                                    showId=int(row["edition_id"]) if row["edition_id"] else None,
                                    repeat={"": None, "0": False, "1": True}[row["repetition"]]))
    if any(not rows for rows in result.values()):
        raise ValueError(f"Missing daily schedule in {path.name}")
    return result


def schedule_counts(day, entries):
    lower, upper = day_bounds(day)
    starts = [entry for entry in entries if lower <= timestamp(entry["start"]) < upper]
    return dict(date=str(day), available=True, source=source_url(day), secondsInDay=upper-lower,
                slots=len(starts), repeatSlots=sum(r["repeat"] is True for r in starts),
                unknownRepeatSlots=sum(r["repeat"] is None for r in starts),
                missingShowId=sum(r["showId"] is None for r in starts),
                coveredSeconds=covered_seconds([(timestamp(r["start"]), timestamp(r["end"])) for r in entries],
                                                lower, upper))


def reviewed_schedules(directory, first, last, archive, *, include_outside):
    """Read overlapping reviewed projections, once per Prague date, independent of participant audits."""
    projected = {}
    folder = directory / "schedules"
    today = datetime.now(PRAGUE).date()
    for path in sorted(folder.glob("*.csv")) + sorted((folder / "daily").glob("*.csv")):
        end = date.fromisoformat(path.stem)
        daily = path.parent.name == "daily"
        if path.stem != end.isoformat() or end >= today:
            raise ValueError(f"Expected a completed Prague day in {path.name}")
        if not (daily and include_outside) and (end < first or end - timedelta(days=0 if daily else 29) > last):
            continue
        if daily:
            days = [str(end)]
        else:
            # Archived windows can contain gaps. Their source manifests name the recovered dates.
            manifest = json.loads((directory / "windows" / f"{end}.json").read_text())
            days = [row[0] for row in manifest["archiveCounts"]]
        for key, entries in read_projection(path, days).items():
            if not first.isoformat() <= key <= last.isoformat() and not (daily and include_outside):
                continue
            counts = schedule_counts(date.fromisoformat(key), entries)
            if key in archive and counts != archive[key]:
                raise ValueError(f"Daily projection conflicts with archived counts for {key}")
            if key in projected and projected[key]["entries"] != entries:
                raise ValueError(f"Conflicting daily schedule entries for {key}")
            projected[key] = dict(schedule=counts, entries=entries)
    return projected


def additional_schedules(directory, projections, first, last):
    result = {key: {**item, "airings": []} for key, item in projections.items()
              if not str(first) <= key <= str(last)}
    if result:
        schedule_slots = {(key, row["id"]): (timestamp(row["start"]), timestamp(row["end"]), row["repeat"])
                          for key, item in result.items() for row in item["entries"]}
        episodes = observed_broadcasts(directory / "broadcasts", date.fromisoformat(min(result)), date.fromisoformat(max(result)))
        for ep in episodes:
            for slot in ep["slots"]:
                day = datetime.fromisoformat(slot["start"]).astimezone(PRAGUE).date().isoformat()
                if day in result:
                    if schedule_slots.get((day, slot["id"])) != (timestamp(slot["start"]), timestamp(slot["end"]), slot["repeat"]):
                        raise ValueError(f"Recording does not match daily schedule slot {slot['id']} for {day}")
                    result[day]["airings"].append(dict(id=slot["id"], start=slot["start"], end=slot["end"], repeat=slot["repeat"],
                        show=ep["show"], topic=ep["topic"], recording=ep["source"], schedule=slot["source"],
                        creditSource=ep.get("creditSource"), organizations=ep["organizations"],
                        externalGuests=None, estimatedMinutes=None,
                        **{field: slot[field] for field in ("programmeQuote", "repeatCandidateOf") if field in slot}))
        for item in result.values():
            item["airings"].sort(key=lambda slot: (timestamp(slot["start"]), slot["id"]))
    return result


def programme_presenters(directory, projections):
    """Keep schedule credits distinct from verified edition participants."""
    result = {}
    seen = set()
    for batch in text_batches(directory):
        for credit in batch.get("programmePresenters", []):
            day, show, name, quote, ids = (credit[key] for key in ("date", "show", "name", "quote", "slotIds"))
            day_source = source_url(date.fromisoformat(day))
            if day not in projections:
                continue
            require(all(isinstance(value, str) and value.strip() for value in (show, name, quote))
                    and name in quote and isinstance(ids, list) and bool(ids),
                    f"Incomplete presenter evidence for {day}")
            entries = {row["id"]: row["title"] for row in projections[day]["entries"]}
            for slot_id in ids:
                key = day, slot_id, name
                require(type(slot_id) is int and entries.get(slot_id) == show and key not in seen,
                        f"Invalid or duplicate presenter credit for {day}, slot {slot_id}")
                seen.add(key)
                result.setdefault(day, []).append(dict(slotId=slot_id, name=name, quote=quote, source=day_source))
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path, help="Saved daily API responses named YYYY-MM-DD.json")
    cli.add_argument("--from", dest="first", type=date.fromisoformat, required=True)
    cli.add_argument("--to", dest="last", type=date.fromisoformat, required=True)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    if args.first > args.last or args.last >= datetime.now(PRAGUE).date():
        cli.error("Choose an inclusive range of completed Prague days")
    write_evidence(args.directory, args.first, args.last, args.out)


if __name__ == "__main__":
    main()
