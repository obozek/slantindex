"""Find text-only leads in the ČRo Plus programme before editorial review."""
import argparse
from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path
import re
import unicodedata

from .__main__ import fetch
from .archive import dates
from .broadcasts import observed_broadcasts
from .schedule import day_bounds, parse_day, source_url


GUEST_CUE = re.compile(
    r"\b(?:host(?:em|y|kami)?\s+(?:[^.?;!]{0,40}\s+)?(?:je|jsou|bude|budou)|pozvání přijal[ai]?)\b",
    re.IGNORECASE,
)


def programme_rows(body, day):
    """Keep only transmissions starting on this Prague day and their text."""
    lower, upper = day_bounds(day)
    starts = {slot.source_id: slot for slot in parse_day(body, day) if lower <= slot.start < upper}
    for row in json.loads(body)["data"]:
        if row["id"] not in starts:
            continue
        slot = starts.pop(row["id"])
        description = row.get("description")
        words = unicodedata.normalize("NFC", description).split() if isinstance(description, str) else []
        yield {
            "id": slot.source_id, "day": day.isoformat(), "show": row["title"],
            "series": slot.show_id, "start": slot.start, "repeat": slot.repeat,
            "text": " ".join(words), "source": source_url(day),
        }


def candidates(rows, episodes):
    known = {slot["id"]: episode["source"] for episode in episodes for slot in episode["slots"]}
    counts = Counter({"scheduled": len(rows)})
    by_description = defaultdict(list)
    for row in rows:
        if row["series"] and row["text"]:
            by_description[row["series"], row["text"]].append(row)

    pending = []
    for row in rows:
        linked = row["id"] in known
        has_text = bool(row["text"])
        guest_cue = bool(GUEST_CUE.search(row["text"]))
        counts["matched"] += linked
        counts["withDescription"] += has_text
        counts["withExplicitGuestCue"] += guest_cue
        if linked:
            continue

        counts["unmatchedWithExplicitGuestCue"] += guest_cue
        same = by_description.get((row["series"], row["text"]), [])
        originals = [other for other in same if other["repeat"] is False]
        known_editions = {known[other["id"]] for other in same if other["id"] in known}
        # A series and identical text provide a lead. Require a unique earlier,
        # already verified original before suggesting an archived edition.
        original = originals[0] if len(originals) == 1 else None
        episode = None
        if (row["repeat"] is True and original and len(known_editions) == 1
                and 0 < row["start"] - original["start"] <= 7 * 86400):
            episode = known.get(original["id"])
        counts["repeatCandidates"] += episode is not None
        pending.append({
            "id": row["id"], "day": row["day"], "show": row["show"], "source": row["source"],
            "repeat": row["repeat"], "explicitGuestCue": guest_cue,
            "candidateEdition": episode,
        })
    return {"counts": dict(counts), "unmatched": pending}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from", dest="first", type=date.fromisoformat, required=True)
    parser.add_argument("--to", dest="last", type=date.fromisoformat, required=True)
    parser.add_argument("--schedule-dir", type=Path, help="Use saved YYYY-MM-DD.json programme responses")
    parser.add_argument("--broadcasts", type=Path, default=Path("data/research/broadcasts"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rows = []
    for day in dates(args.first, args.last):
        body = ((args.schedule_dir / f"{day}.json").read_bytes() if args.schedule_dir
                else fetch(source_url(day)))
        rows.extend(programme_rows(body, day))
    result = candidates(rows, observed_broadcasts(args.broadcasts, args.first, args.last))
    result.update(first=str(args.first), last=str(args.last))
    with args.out.open("x", encoding="utf-8") as output:
        json.dump(result, output, ensure_ascii=False, indent=2)
        output.write("\n")
    print(json.dumps(result["counts"], ensure_ascii=False))


if __name__ == "__main__":
    main()
