"""Allocate actual broadcast intervals before applying any display filters."""
from collections import defaultdict
from fractions import Fraction

from .editorial import AXES
from .schedule import timestamp

MIN_GUESTS = 3
MIN_APPEARANCES = 10
MIN_COVERAGE = Fraction(3, 5)


def applied_scores(ep, person, app, reviews):
    def current(subject, axis):
        if not subject or not ep["made"]:
            return None
        for r in reviews.get((subject, axis), ()):
            if r["since"] <= ep["made"] and (not r["until"] or ep["made"] < r["until"]):
                return r
        return None

    result = {}
    for axis in AXES:
        capacity = app["capacity"]
        personal = current(person, axis)
        if capacity == "politician" and personal and personal["status"] == "scored":
            subject = person
        elif capacity in ("politician", "institution"):
            subject = app.get("represents")
        else:
            subject = person if capacity == "independent" else None
        chosen = current(subject, axis)
        result[axis] = {
            "subject": subject, "assessment": chosen["id"] if chosen else None,
            "status": chosen["status"] if chosen else "awaiting",
            "score": chosen.get("score") if chosen else None,
        }
    return result


def allocate(air, ep):
    """Split at segment boundaries and share each elementary interval only once."""
    start = timestamp(air["start"])
    segments = air["segments"]
    points = sorted({p for s in segments for p in (s["start"], s["end"])})
    for left, right in zip(points, points[1:]):
        active = [s for s in segments if s["start"] <= left < s["end"]]
        if not active or any(not s["complete"] for s in active):
            continue
        people = {p for s in active for p in s["people"]}
        speakers = {p for p in people if set(ep["appearances"][p]["roles"]) != {"presenter"}}
        for p in sorted(people):
            share = len(speakers) if p in speakers else 1
            estimated = share > 1 or any(s["estimated"] for s in active if p in s["people"])
            yield p, start+left, start+right, share, estimated


def contributions(records, station):
    reviews = defaultdict(list)
    for r in records["assessment"].values():
        if r["decision"] == "approved" and r["publishable"]:
            reviews[r["subject"], r["axis"]].append(r)
    rows = {}
    intervals = defaultdict(list)
    for air in records["airing"].values():
        if air["station"] != station:
            continue
        ep = records["episode"][air["episode"]]
        allocations = list(allocate(air, ep))
        people = set(ep["appearances"]) if air["kind"] == "first" else {a[0] for a in allocations}
        for p in people:
            app = ep["appearances"][p]
            key = (air["id"], p)
            rows[key] = {
                "airing": air["id"], "episode": ep["id"], "show": ep["show"],
                "person": p, "roles": app["roles"], "represents": app.get("represents"),
                "journalists": sorted(k for k,v in ep["appearances"].items() if "presenter" in v["roles"]),
                "first": timestamp(air["start"]) if air["kind"] == "first" else None,
                "spans": [], "axes": applied_scores(ep, p, app, reviews),
            }
        for p, left, right, share, estimated in allocations:
            intervals[p].append((left, right, (air["id"], p), share, estimated))
    # Two records may describe the same person's airtime. Sweep on UTC time.
    # Conflicting simultaneous episode identities leave the overlap uncredited.
    for spans in intervals.values():
        events = defaultdict(lambda: [[], []])
        for span in spans:
            events[span[0]][1].append(span)
            events[span[1]][0].append(span)
        active = set()
        last = None
        for point, (ends, starts) in sorted(events.items()):
            if active and len({rows[s[2]]["episode"] for s in active}) == 1:
                chosen = min(active, key=lambda s: (s[3], s[4], s[2]))
                rows[chosen[2]]["spans"].append((last, point, chosen[3], chosen[4]))
            active.difference_update(ends)
            active.update(starts)
            last = point
    return sorted(rows.values(), key=lambda r: (r["airing"], r["person"]))


def window_rows(rows, lower, upper, roles, *, person=None, show=None, institution=None, journalist=None):
    result = []
    for row in rows:
        if not set(roles).intersection(row["roles"]):
            continue
        if (person and row["person"] != person) or (show and row["show"] != show):
            continue
        if institution and institution != row["represents"]:
            continue
        if journalist and (journalist not in row["journalists"] or journalist == row["person"]):
            continue
        seconds = estimated = Fraction()
        for start, end, share, is_estimate in row["spans"]:
            duration = Fraction(max(0, min(end,upper)-max(start,lower)), share)
            seconds += duration
            if is_estimate:
                estimated += duration
        original = row["first"] is not None and lower <= row["first"] < upper
        if seconds or original:
            result.append({k:v for k,v in row.items() if k not in ("spans","first")} |
                          {"seconds": seconds, "estimated": estimated, "original": original})
    return result


def measure(rows, axis, weighting="time"):
    """Return exact underlying statistics. Only public_measure crosses the publication boundary."""
    bins = {i: Fraction() for i in range(-2,3)}
    missing = defaultdict(Fraction)
    scored_people, originals = set(), set()
    for r in rows:
        applied = r["axes"][axis]
        weight = r["seconds"] if weighting == "time" else int(r["original"])
        if applied["score"] is not None and r["original"]:
            originals.add((r["episode"],r["person"]))
        if not weight:
            continue
        if applied["score"] is None:
            missing[applied["status"]] += weight
        else:
            bins[applied["score"]] += weight
            scored_people.add(r["person"])
    known = sum(bins.values())
    total = known + sum(missing.values())
    weighted = sum(score*weight for score,weight in bins.items())
    sensitive_total = total - missing.get("inapplicable", 0)
    uncertain = sensitive_total - known
    coverage = known/total if total else None
    reviewed = (total-missing.get("awaiting",0))/total if total else None
    reasons = []
    if len(scored_people) < MIN_GUESTS:
        reasons.append("guests")
    if len(originals) < MIN_APPEARANCES:
        reasons.append("appearances")
    if coverage is None or coverage < MIN_COVERAGE:
        reasons.append("coverage")
    return dict(index=weighted/known if known else None, coverage=coverage, reviewed=reviewed,
                sensitivity=[(weighted+bound*uncertain)/sensitive_total for bound in (-2,2)]
                if sensitive_total else None, bins=bins, missing=dict(missing), total=total,
                guests=len(scored_people), appearances=len(originals), reasons=reasons)


def public_measure(rows, axis, weighting, *, complete=True):
    data = measure(rows, axis, weighting)
    if not complete:
        data["reasons"].append("schedule")
    if data["reasons"]:
        data.update(index=None, sensitivity=None)
    return data


def summarize(rows, *, complete=True):
    voices = defaultdict(Fraction)
    for r in rows:
        voices[r["person"]] += r["seconds"]
    seconds = sum(voices.values())
    return {
        "axes": {axis:{w:public_measure(rows, axis, w, complete=complete) for w in ("time","episode")} for axis in AXES},
        "seconds": seconds, "estimated": sum(r["estimated"] for r in rows),
        "voiceCount": len(voices), "originals": len({(r["episode"],r["person"]) for r in rows if r["original"]}),
        "voices": sorted(voices.items(), key=lambda kv:(-kv[1],kv[0])),
        "largestShare": max(voices.values())/seconds if seconds else None,
    }
