"""Audit both schedule pilot weeks against reviewed station/recording links without retaining credits."""
from collections import Counter, defaultdict
from datetime import date, timedelta
import json
from pathlib import Path
from time import sleep

from .__main__ import fetch
from .archive import dates
from .broadcasts import observed_broadcasts
from .schedule import day_bounds, parse_day, source_url, timestamp


def audit(first):
    last = first + timedelta(days=6)
    matched = {slot["id"]: slot for ep in observed_broadcasts(Path("data/research/broadcasts"), first, last)
               for slot in ep["slots"]}
    groups = defaultdict(Counter)
    shows = defaultdict(Counter)
    for day in dates(first, last):
        lower, upper = day_bounds(day)
        end = lower
        for slot in parse_day(fetch(source_url(day)), day):
            if slot.start < lower:
                end = max(end, slot.end)
                continue
            genre = slot.genre or "unknown"
            counts = groups[genre]
            counts["slots"] += 1
            counts["without_show_id"] += slot.show_id is None
            counts["overlapping_starts"] += slot.start < end
            end = max(end, slot.end)
            match = matched.get(slot.source_id)
            confirmed = bool(match and timestamp(match["start"]) == slot.start and timestamp(match["end"]) == slot.end)
            counts["confirmed"] += confirmed
            counts["timing_conflicts"] += bool(match and not confirmed)
            by_show = shows[f"{genre}/{slot.show_id or 'unknown'}"]
            by_show["slots"] += 1
            by_show["confirmed"] += confirmed
        sleep(0.25)
    return dict(first=str(first), last=str(last), genres=groups, shows=shows)


if __name__ == "__main__":
    for first in (date(2024,12,2), date(2026,11,16)):
        print("PILOT " + json.dumps(audit(first), sort_keys=True), flush=True)
    day = date(2026,11,25)
    names = [r.get("title","").casefold() for r in json.loads(fetch(source_url(day)))["data"]]
    print("PROKOP_SHOW_SLOTS", sum(name == "život k nezaplacení" for name in names))
