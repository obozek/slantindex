"""Verify repeat evidence against a public SQLite build and measure confirmed clip coverage."""
import argparse
from contextlib import closing
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sqlite3


def read(path):
    return json.loads(path.read_text())


def ticks(value):
    scaled = Decimal(str(value)) * 10
    if scaled != int(scaled):
        raise ValueError(f"Expected tenths of a second: {value}")
    return int(scaled)


def union(intervals):
    merged = []
    for a, b in sorted(intervals):
        if a >= b:
            continue
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return merged


def confirmed(scan):
    """Keep adjacent eight-second hits with stable offsets spanning at least 24 seconds."""
    groups = []
    start = end = low = high = None
    if scan["windowSeconds"] != 8 or scan["threshold"] != 0.55:
        raise ValueError("Unexpected scan settings")
    probes = 0
    for i in scan["intervals"]:
        a, b, offset = (ticks(i[k]) for k in ("referenceStart", "referenceEnd", "offsetSeconds"))
        if (a < 0 or b - a < 80 or b - a > i["probes"] * 80 or ticks(i["aircheckStart"]) != a + offset
                or ticks(i["aircheckEnd"]) != b + offset
                or i["probes"] < 1 or i["minSimilarity"] < scan["threshold"]):
            raise ValueError("Invalid matched interval")
        probes += i["probes"]
        if start is None or a > end or max(high, offset) - min(low, offset) > 2:
            if start is not None and end - start >= 240:
                groups.append((start, end))
            start, end, low, high = a, b, offset, offset
        else:
            end, low, high = max(end, b), min(low, offset), max(high, offset)
    if probes != scan["matchedProbes"] or probes > scan["probes"]:
        raise ValueError("Invalid matched probe count")
    if start is not None and end - start >= 240:
        groups.append((start, end))
    return union(groups)


def measure(db, research, manifest, details, aircheck_dir=None):
    if Path(manifest["commentaryFile"]).name != manifest["commentaryFile"]:
        raise ValueError("Expected a commentary filename")
    corpus = read(research / "airtime" / manifest["commentaryFile"])
    editions = {e["source"]: e for e in corpus["editions"]}
    results = []
    seen = set()
    for e in manifest["editions"]:
        reference = editions[e["source"]]
        if e["recording"] != reference["audio"]:
            raise ValueError("Mismatched reference audio")
        clips = {c["source"]: c for c in reference["clips"]}
        catalog = db.execute("SELECT source FROM clip WHERE recording=?", (e["source"],))
        if set(clips) != {source for source, in catalog}:
            raise ValueError("Clip catalog differs from public SQLite")
        expected_slots = {slot for slot, in db.execute(
            "SELECT id FROM airing WHERE recording=? AND repeat=1", (e["source"],))}
        if {air["slotId"] for air in e["airings"]} != expected_slots:
            raise ValueError("Repeat slots differ from public SQLite")
        public_bounds = {}
        for source, start, end in db.execute(
                "SELECT source,start_second,end_second FROM clip_interval WHERE recording=? ORDER BY start_second",
                (e["source"],)):
            public_bounds.setdefault(source, []).append([ticks(start), ticks(end)])
        for source, clip in clips.items():
            bounds = union((ticks(i["edition"][0]), ticks(i["edition"][1])) for i in clip["intervals"])
            if bounds != public_bounds.get(source, []):
                raise ValueError(f"Clip bounds differ from public SQLite for {source}")
        for air in e["airings"]:
            slot_id = air["slotId"]
            slot = db.execute("SELECT recording,start,repeat FROM airing WHERE id=?", (slot_id,)).fetchone()
            if slot_id in seen or slot != (e["source"], air["scheduledStart"], 1):
                raise ValueError(f"Invalid repeat slot {slot_id}")
            if aircheck_dir:
                with (aircheck_dir / f"{slot_id}.mp3").open("rb") as stream:
                    if hashlib.file_digest(stream, "sha256").hexdigest() != air["aircheck"]["sha256"]:
                        raise ValueError(f"Aircheck checksum differs for slot {slot_id}")
            seen.add(slot_id)
            intervals = confirmed(air["audioMatch"])
            all_clips = []
            covered = {}
            for source, clip_bounds in public_bounds.items():
                hits = union((max(a, c), min(b, d)) for a, b in intervals for c, d in clip_bounds)
                hits = [(a, b) for a, b in hits if b - a >= 80]
                if hits:
                    covered[source] = sum(b - a for a, b in hits) / 10
                    all_clips.extend(hits)
            record = dict(slotId=slot_id, verifiedEditionSeconds=sum(b - a for a, b in intervals) / 10,
                          clips=len(covered), verifiedCommentarySeconds=sum(b - a for a, b in union(all_clips)) / 10)
            if "differentEditionControl" in air:
                control = air["differentEditionControl"]
                other = editions[control["source"]]
                if other["audio"] != control["recording"] or other["source"] == e["source"]:
                    raise ValueError(f"Invalid control for slot {slot_id}")
                record["controlEditionSeconds"] = sum(b - a for a, b in confirmed(control["audioMatch"])) / 10
            if details:
                record["clipSeconds"] = covered
            results.append(record)
    return results


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--research-dir", type=Path, required=True)
    p.add_argument("--sqlite", type=Path, required=True, help="Built public slantindex.sqlite")
    p.add_argument("manifest", type=Path, help="Research JSON containing editions and repeat airchecks")
    p.add_argument("--details", action="store_true", help="Include per-clip seconds for each repeat")
    p.add_argument("--aircheck-dir", type=Path, help="Also verify SHA-256 of local <slotId>.mp3 files")
    args = p.parse_args()
    with closing(sqlite3.connect(args.sqlite.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        records = measure(db, args.research_dir, read(args.manifest), args.details, args.aircheck_dir)
    print(json.dumps(dict(airings=len(records), clipMatches=sum(r["clips"] for r in records),
                          verifiedCommentarySeconds=round(sum(r["verifiedCommentarySeconds"] for r in records), 1),
                          repeats=records), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
