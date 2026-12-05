"""Allocate actual broadcast intervals before applying any display filters."""
from collections import Counter, defaultdict
from fractions import Fraction

from .editorial import AXES, verify_premieres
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
    # Adding a float offset to a Unix timestamp loses subsecond precision before
    # the interval is clipped or shared. Preserve the decimal audio coordinates.
    instants = {p: start + (Fraction(str(p)) if isinstance(p, float) else p) for p in points}
    for left, right in zip(points, points[1:]):
        active = [s for s in segments if s["start"] <= left < s["end"]]
        if not active or any(not s["complete"] for s in active):
            continue
        people = {p for s in active for p in s["people"]}
        # A presenting credit with only staff roles does not divide the external guests' share.
        # Preserve a documented guest or external commentator role on the same appearance.
        speakers = {p for p in people
                    if set(ep["appearances"][p]["roles"]) - {"presenter", "staff"}
                    or "presenter" not in ep["appearances"][p]["roles"]}
        for p in sorted(people):
            share = len(speakers) if p in speakers else 1
            estimated = share > 1 or any(s["estimated"] for s in active if p in s["people"])
            yield p, instants[left], instants[right], share, estimated


def contributions(records, station):
    # Also validate existing databases that predate the chronology check.
    verify_premieres(a for a in records["airing"].values() if a["station"] == station)
    reviews = defaultdict(list)
    for r in records["assessment"].values():
        if r["decision"] == "approved" and r["publishable"]:
            reviews[r["subject"], r["axis"]].append(r)
    rows = {}
    events = defaultdict(lambda: [[], []])
    episode_changes = defaultdict(Counter)
    for air in records["airing"].values():
        if air["station"] != station:
            continue
        ep = records["episode"][air["episode"]]
        episode_changes[timestamp(air["start"])][ep["id"]] += 1
        episode_changes[timestamp(air["end"])][ep["id"]] -= 1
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
            key = (air["id"], p)
            events[left][1].append((key, share, estimated))
            events[right][0].append(key)

    # A station has one timeline. When two candidate airings disagree about the
    # episode or the active people, leave the overlap unassigned for everybody.
    active = {}
    active_episodes = Counter()
    previous = None
    for point in sorted(events.keys() | episode_changes.keys()):
        by_airing = defaultdict(dict)
        for (airing, person), timing in active.items():
            by_airing[airing][person] = timing
        if by_airing and len(active_episodes) == 1:
            identity = {frozenset((p, timing[0]) for p, timing in people.items())
                        for people in by_airing.values()}
            if len(identity) == 1:
                canonical = min(by_airing, key=lambda a: (records["airing"][a]["kind"] != "first", a))
                for person, (share, _) in by_airing[canonical].items():
                    estimated = any(people[person][1] for people in by_airing.values())
                    rows[canonical, person]["spans"].append((previous, point, share, estimated))
        ends, starts = events.get(point, ((), ()))
        for key in ends:
            del active[key]
        for key, share, estimated in starts:
            active[key] = (share, estimated)
        if point in episode_changes:
            active_episodes += episode_changes[point]
        previous = point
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


def publication_reasons(guests, appearances, coverage):
    reasons = []
    if guests < MIN_GUESTS:
        reasons.append("guests")
    if appearances < MIN_APPEARANCES:
        reasons.append("appearances")
    if coverage is None or coverage < MIN_COVERAGE:
        reasons.append("coverage")
    return reasons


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
    reasons = publication_reasons(len(scored_people), len(originals), coverage)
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
