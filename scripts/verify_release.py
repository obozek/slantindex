"""Recompute the station results using public JSON and Python's standard library."""
import argparse
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

PRAGUE = ZoneInfo("Europe/Prague")
AXES = ("economic", "cultural")
ROLES = {"externi": {"guest", "commentator"}, "hoste": {"guest"}, "komentatori": {"commentator"},
         "redakce": {"staff"}, "moderatori": {"presenter"}, "vsichni": {"guest", "commentator", "staff", "presenter"}}


def check(actual, expected, field):
    if isinstance(expected, (int, float, Fraction)) and not isinstance(expected, bool):
        equal = type(actual) in (int, float, Fraction) and math.isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-8)
    else:
        equal = actual == expected
    if isinstance(expected, bool):
        equal = actual is expected
    if not equal:
        raise ValueError(f"{field}: published {actual!r}, expected {expected!r}")


def instant(value):
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError(f"Missing UTC offset in {value}")
    return int(stamp.timestamp())


def midnight(day):
    return int(datetime.combine(day, time.min, PRAGUE).timestamp())


def dated_evidence(records, person, episode, axis):
    app = episode["appearances"][person]
    exclusion = app.get("exclusions", {}).get(axis)
    if exclusion is not None:
        if not all(exclusion.get(k) for k in ("reason", "quote", "author", "date", "source", "origin", "ruleVersion")):
            raise ValueError("Incomplete public exclusion")
        return dict(subject=None, assessment=None, score=None, status="excluded")
    made = episode["made"]
    reviews = {r["subject"]: (key, r) for key, r in records["assessment"].items()
               if r["axis"] == axis and made and r["since"] <= made and (not r["until"] or made < r["until"])}
    subject = app["represents"] if app["capacity"] in ("institution", "politician") else None
    if app["capacity"] == "independent" or (app["capacity"] == "politician" and
                                            reviews.get(person, (None, {}))[1].get("status") == "scored"):
        subject = person
    key, review = reviews.get(subject, (None, {}))
    if review.get("score") is not None:
        for field in ("quote", "url", "author", "date"):
            if not (review.get("evidence") or {}).get(field):
                raise ValueError(f"Missing {field} for assessment {key}")
    return dict(subject=subject, assessment=key, score=review.get("score"), status=review.get("status", "awaiting"))


def station_credits(data, lower, upper):
    """Reference implementation: inspect whole elementary intervals on the single station timeline."""
    records = data["records"]
    airings = []
    segments = []
    boundaries = {lower, upper}
    originals = set()
    for airing, air in records["airing"].items():
        if air["station"] != data["station"]:
            continue
        start, end = instant(air["start"]), instant(air["end"])
        if start >= upper or end <= lower:
            continue
        airings.append((start, end, air["episode"]))
        boundaries.update((max(lower, start), min(upper, end)))
        people = records["episode"][air["episode"]]["appearances"]
        if air["kind"] == "first" and lower <= start < upper:
            originals.update((airing, p) for p in people)
        for seg in air["segments"]:
            if not 0 <= seg["start"] < seg["end"] <= end - start:
                raise ValueError(f"Segment outside airing {airing}")
            offsets = [Fraction(str(seg[k])) if isinstance(seg[k], float) else seg[k] for k in ("start", "end")]
            left, right = max(lower, start + offsets[0]), min(upper, start + offsets[1])
            if left < right:
                segments.append((left, right, airing, seg))
                boundaries.update((left, right))

    amounts = defaultdict(Fraction)
    estimates = defaultdict(Fraction)
    edges = sorted(boundaries)
    for left, right in zip(edges, edges[1:]):
        # Programme identity can conflict even when only one programme has credits.
        if len({episode for start, end, episode in airings if start <= left and right <= end}) != 1:
            continue
        by_airing = defaultdict(list)
        for start, end, airing, seg in segments:
            if start <= left and right <= end:
                by_airing[airing].append(seg)
        claims = {}
        for airing, parts in by_airing.items():
            if any(not part["complete"] for part in parts):
                continue
            people = {p for part in parts for p in part["people"]}
            if people:
                claims[airing] = people
        identities = {(records["airing"][a]["episode"], frozenset(people)) for a, people in claims.items()}
        if len(identities) != 1:
            continue
        episode, people = identities.pop()
        owner = min(claims, key=lambda a: (records["airing"][a]["kind"] != "first", a))
        apps = records["episode"][episode]["appearances"]
        speakers = {p for p in people if set(apps[p]["roles"]) != {"presenter"}}
        for person in people:
            divisor = len(speakers) if person in speakers else 1
            amount = Fraction(right - left, divisor)
            amounts[owner, person] += amount
            if divisor > 1 or any(seg["estimated"] and person in seg["people"]
                                  for a in claims for seg in by_airing[a]):
                estimates[owner, person] += amount

    rows = {}
    for airing, person in sorted(amounts.keys() | originals):
        episode = records["airing"][airing]["episode"]
        ep = records["episode"][episode]
        app = ep["appearances"][person]
        rows[airing, person] = dict(episode=episode, person=person, roles=app["roles"], represents=app["represents"],
                                    seconds=amounts[airing, person], estimated=estimates[airing, person],
                                    original=(airing, person) in originals,
                                    axes={axis: dated_evidence(records, person, ep, axis) for axis in AXES})
    return rows


def published_credits(data, lower, upper):
    """Observed named editions publish allocated credits with evidence, without individual segment boundaries."""
    records = data["records"]
    rows = {}
    for row in data["views"]["prehled"]["filters"]["vsichni"]["credits"]:
        air = records["airing"][row["airing"]]
        ep = records["episode"][air["episode"]]
        person = row["person"]
        app = ep["appearances"][person]
        start, end = instant(air["start"]), instant(air["end"])
        check(air["station"], data["station"], "credit station")
        if not 0 <= row["estimated"] <= row["seconds"] <= min(end, upper) - max(start, lower) + 1e-8:
            raise ValueError(f"Invalid window credit for {row['airing']}/{person}")
        if lower <= start and end <= upper:
            ledger = data["ledger"][row["airing"] + "/" + person]
            for field in ("estimated", "seconds"):
                check(row[field], ledger[field], "ledger " + field)
        rows[row["airing"], person] = dict(
            episode=air["episode"], person=person, roles=app["roles"], represents=app["represents"],
            seconds=Fraction(str(row["seconds"])), estimated=Fraction(str(row["estimated"])),
            original=air["kind"] == "first" and lower <= start < upper,
            axes={axis: dated_evidence(records, person, ep, axis) for axis in AXES})
    return rows


def calculate_axis(rows, axis, weighting, complete):
    bins = {score: Fraction() for score in range(-2, 3)}
    missing = defaultdict(Fraction)
    people, firsts = set(), set()
    for row in rows:
        applied = row["axes"][axis]
        score = applied["score"]
        weight = row["seconds"] if weighting == "time" else int(row["original"])
        if score is not None and row["original"]:
            firsts.add((row["person"], row["episode"]))
        if weight:
            if score is None:
                missing[applied["status"]] += weight
            else:
                people.add(row["person"])
                bins[score] += weight
    scored = sum(bins.values())
    total = scored + sum(missing.values())
    eligible = total - missing.get("excluded", 0)
    coverage = scored / eligible if eligible else None
    failures = []
    if len(people) < 3:
        failures.append("guests")
    if len(firsts) < 10:
        failures.append("appearances")
    if not eligible or 5 * scored < 3 * eligible:
        failures.append("coverage")
    if not complete:
        failures.append("schedule")
    weighted = sum(k * v for k, v in bins.items())
    expected = dict(total=total, guests=len(people), appearances=len(firsts), coverage=coverage,
                    reviewed=(eligible - missing.get("awaiting", 0)) / eligible if eligible else None,
                    index=None if failures else weighted / scored, reasons=failures)
    denominator = eligible
    sensitivity = None if failures else [
        (weighted + bound * (denominator - scored)) / denominator for bound in (-2, 2)]
    return dict(expected, bins={str(k): v for k, v in bins.items()}, missing=dict(missing), sensitivity=sensitivity)


def compare_measure(reading, expected, path):
    for field, value in expected.items():
        if isinstance(value, dict):
            check(set(reading[field]), set(value), f"{path}.{field} keys")
            for key, count in value.items():
                check(reading[field][key], count, f"{path}.{field}.{key}")
        elif isinstance(value, list) and field == "sensitivity":
            check(len(reading[field]), len(value), path + ".sensitivity length")
            for i, bound in enumerate(value):
                check(reading[field][i], bound, f"{path}.sensitivity[{i}]")
        else:
            check(reading[field], value, f"{path}.{field}")


def verify_sample(data, slots, lower, upper):
    audit = data["researchWindow"]
    for review in audit.get("assessments", {}).values():
        verify_assessment_corrections(review)
    by_show = defaultdict(list)
    used = set()
    for row in data["airtime"]:
        if "externalGuests" not in row or "slotId" not in row:
            raise ValueError("This earlier release does not expose guest counts per transmission")
        label = f"{row['show']} at {row['start']}"
        key = (row["recording"], instant(row["start"]))
        if key in used:
            raise ValueError(f"Duplicate timing evidence for {label}")
        used.add(key)
        start, end = key[1], instant(row["end"])
        day = datetime.fromtimestamp(start, PRAGUE)
        check(row["schedule"], f"https://api.rozhlas.cz/data/v2/schedule/day/{day:%Y/%m/%d}/plus.json", label + " schedule")
        if not 0 <= row["minutes"] <= (min(upper, end) - max(start, lower)) / 60 + 1e-8:
            raise ValueError(f"External minutes outside broadcast window for {label}")
        if type(row["externalGuests"]) is not int or row["externalGuests"] < 0:
            raise ValueError(f"Invalid external guest count for {label}")
        if row["slotId"] is not None:
            ep, slot = slots[row["slotId"]]
            check((row["recording"], row["show"], start, end, row["schedule"]),
                  (ep["source"], ep["show"], instant(slot["start"]), instant(slot["end"]), slot["source"]), label)
        if row["externalGuests"]:
            by_show[row["show"]].append(row)
        else:
            check(row["minutes"], 0, label)
    check(set(audit["shows"]), set(by_show), "audited programmes")
    def compare(rows, totals, label):
        counts = [r["externalGuests"] for r in rows]
        if type(totals["guests"]) is not int or not max(counts, default=0) <= totals["guests"] <= sum(counts):
            raise ValueError(f"{label} unique guest count is incompatible with individual airings")
        check(totals["episodes"], len({r["recording"] for r in rows}), label + ".episodes")
        check(totals["airings"], len(rows), label + ".airings")
        check(totals["minutes"], sum(r["minutes"] for r in rows), label + ".minutes")
    for label, rows in by_show.items():
        compare(rows, audit["shows"][label], label)
    compare([r for group in by_show.values() for r in group], audit, "audited sample")
    check(sum(audit["organizationMinutes"].values()), audit["representedMinutes"], "represented minutes")
    check(audit["scheduleSlots"], data["slots"], "audited schedule")
    scheduled = {row["id"]: row for rows in (data.get("scheduleEntries") or {}).values() for row in rows}
    editions = {ep["source"]: ep for ep in data["broadcasts"]}
    ledger_by_edition = defaultdict(list)
    for row in data["airtime"]:
        check(row.get("kind", "unknown") in ("first", "repeat", "unknown"), True, "audited transmission kind")
        ledger_by_edition[row["recording"]].append(row)
    premiere_slots = {}
    for recording, terms in ledger_by_edition.items():
        firsts = [row for row in terms if row.get("kind") == "first"]
        if len(firsts) != 1 or firsts[0]["slotId"] is None:
            continue
        first, = firsts
        ep, slot = slots[first["slotId"]]
        entry = scheduled.get(slot["id"])
        start = instant(slot["start"])
        if (not ep.get("creditSource") or slot["repeat"] is not False or not entry
                or entry["repeat"] is not False
                or (instant(entry["start"]), instant(entry["end"])) != (start, instant(slot["end"]))
                or any(s["id"] != slot["id"] and instant(s["start"]) <= start for s in ep["slots"])
                or any(instant(t["start"]) < start for t in terms)
                or datetime.fromtimestamp(start, PRAGUE).date().isoformat() != ep["date"]):
            continue
        premiere_slots[recording] = slot["id"]
    for axis in AXES:
        bins = {str(k): 0 for k in range(-2, 3)}
        reviewed_missing = defaultdict(Fraction)
        excluded = Fraction()
        people = set()
        originals = set()
        covered_slots = defaultdict(Fraction)
        for decision in audit.get("decisions", []):
            if decision["axis"] != axis:
                continue
            terms = [row for row in ledger_by_edition[decision["recording"]] if row["externalGuests"]]
            check(sorted(decision["slots"]), sorted(t["slotId"] for t in terms), "reviewed transmissions")
            premiere = premiere_slots.get(decision["recording"])
            check(decision.get("premiereSlot"), premiere if premiere in decision["slots"] else None, "reviewed premiere")
            if episode := editions.get(decision["recording"]):
                check(decision["source"], episode["creditSource"], "edition evidence")
                check(decision["date"], episode["date"], "edition date")
            if not all(decision[k] for k in ("person", "quote", "reason", "author")):
                raise ValueError("Incomplete relevance evidence")
            verify_contribution_corrections(decision)
            if decision["status"] in ("excluded", "awaiting"):
                check(decision.get("assessment"), None, "unscored relevance assessment")
            else:
                check(decision["status"], "relevant", "contribution relevance")
            for term in terms:
                slot = term["slotId"]
                ep, _ = slots[slot]
                if term["externalGuests"] == 1:
                    check(decision.get("creditMethod"), None, "single-guest credit method")
                    check(decision.get("participantCount"), None, "single-guest participant count")
                    divisor = 1
                else:
                    check(decision.get("creditMethod"), "equal-share", "multi-guest credit method")
                    check(decision.get("participantCount"), term["externalGuests"],
                          "multi-guest participant count")
                    divisor = term["externalGuests"]
                share = Fraction(1, divisor)
                if covered_slots[slot] + share > 1:
                    raise ValueError("Reviewed shares exceed transmission weight")
                covered_slots[slot] += share
                if decision["status"] == "excluded":
                    excluded += Fraction(str(term["minutes"])) / divisor
                    continue
                if decision["status"] == "awaiting":
                    reviewed_missing["awaiting"] += Fraction(str(term["minutes"])) * 60 / divisor
                    continue
                weight = Fraction(str(term["minutes"])) * 60 / divisor
                if decision["assessment"] is None:
                    reviewed_missing["insufficient"] += weight
                    continue
                review = audit["assessments"][decision["assessment"]]
                represented = (decision["capacity"] in ("politician", "institution")
                               and review["organization"] == decision["organization"]
                               and review["organization"] in ep["organizations"])
                personal = (decision["capacity"] in ("independent", "politician", "public-official", "expert")
                            and review["organization"] is None
                            and decision.get("subject") == review["subject"])
                if not (review["decision"] == "approved" and review["publishable"] is True
                        and review["axis"] == axis and (represented or personal)
                        and review["since"] <= ep["date"] and (not review["until"] or ep["date"] < review["until"])):
                    raise ValueError("Inapplicable assessment owner")
                if review["status"] == "scored":
                    bins[str(review["score"])] += weight
                    if slot == premiere:
                        originals.add((decision["recording"], decision["person"]))
                    if term["minutes"]:
                        people.add(decision["person"])
                else:
                    check(review["score"], None, "unresolved assessment score")
                    if review["status"] not in ("disputed", "insufficient"):
                        raise ValueError("Invalid reviewed assessment status")
                    reviewed_missing[review["status"]] += weight
        eligible = Fraction(str(audit["minutes"])) - excluded
        approved = audit["approved"][axis]
        scored = sum(bins.values()) / 60
        check(approved["scoredMinutes"], scored, "approved minutes")
        check(approved["scoredGuests"], len(people), "scored guests")
        check(approved["firstAppearances"], len(originals), "documented premieres")
        for scenario in ("approved", "includingProposals"):
            result = audit[scenario][axis]
            denominator = eligible if scenario == "approved" else audit["minutes"]
            minutes = result["scoredMinutes"]
            if not 0 <= minutes <= denominator:
                raise ValueError("Scored minutes outside denominator")
            check(result["coverage"], minutes / denominator if denominator else None, scenario + ".coverage")
            check(result["missingMinutes"], max(0, 0.6 * denominator - minutes), scenario + ".missing")
        reading = data["views"]["prehled"]["filters"]["externi"]["summary"]["axes"][axis]["time"]
        reasons = [] if len(people) >= 3 else ["guests"]
        if len(originals) < 10:
            reasons.append("appearances")
        if not eligible or 5 * scored < 3 * eligible:
            reasons.append("coverage")
        if data["recovered"] != len(data["days"]):
            reasons.append("schedule")
        weighted = sum(int(value) * seconds for value, seconds in bins.items())
        index = None if reasons else weighted / (scored * 60)
        limit = eligible * 60
        sensitivity = None if reasons else [(weighted + bound * (limit - scored * 60)) / limit for bound in (-2, 2)]
        for field, value in (("total", audit["minutes"] * 60), ("index", index), ("coverage", approved["coverage"]),
                             ("guests", len(people)), ("appearances", len(originals)), ("reviewed", None)):
            check(reading[field], value, f"{axis}.time.{field}")
        if sensitivity is None:
            check(reading["sensitivity"], None, f"{axis}.time.sensitivity")
        else:
            for actual, expected in zip(reading["sensitivity"], sensitivity, strict=True):
                check(actual, expected, f"{axis}.time.sensitivity")
        for key, weight in bins.items():
            check(reading["bins"][key], weight, f"{axis}.bin.{key}")
        for status, weight in reviewed_missing.items():
            check(reading["missing"].get(status, 0), weight, status + " weight")
        check(reading["missing"].get("unclassified", 0),
              (eligible-scored)*60-sum(reviewed_missing.values()), "unresolved weight")
        check(reading["missing"].get("excluded", 0), excluded*60, "excluded weight")
        if "eligible" in reading:
            check(reading["eligible"], eligible*60, "eligible weight")
        if "excluded" in reading:
            check(reading["excluded"], excluded*60, "displayed excluded weight")
        check(reading["reasons"], reasons, f"{axis}.time.reasons")
    return {"airingsWithExternalGuests": audit["airings"],
            "airingsWithPositiveMinutes": sum(r["minutes"] > 0 for r in data["airtime"]),
            "estimatedMinutes": audit["minutes"]}


def verify_trends(data):
    """Check calendar windows once per series. Synthetic historical weights can be replayed from segments."""
    available = {date.fromisoformat(d["date"]) for d in data["archive"] if d["available"]}
    end = date.fromisoformat(data["last"])
    earliest = min(available, default=date.fromisoformat(data["first"]))
    history_days = min(730, max(30, (end - earliest).days + 1))
    # The fixture has 120 days. Cache the same station allocation across programmes and role filters.
    @lru_cache(maxsize=256)
    def allocated(first, last):
        return station_credits(data, midnight(first), midnight(last + timedelta(days=1)))

    @lru_cache(maxsize=2048)
    def coverage(last, length):
        return sum(last - timedelta(days=i) in available for i in range(length))

    verified = 0
    checked_empty = set()
    for slug, view in data["views"].items():
        if view["kind"] not in ("station", "show"):
            continue
        length = 90 if view["kind"] == "show" else 30
        for role, selection in view["filters"].items():
            shared = selection.get("trendWindow")
            points = data["emptyTrends"][str(shared)] if shared is not None else selection["trend"]
            check(len(points), history_days, f"{slug}/{role} history length")
            for axis in AXES:
                check(selection["summary"]["axes"][axis]["time"]["index"], points[-1][axis],
                      f"{slug}/{role} latest {axis} index")
            if shared is not None:
                check(shared, length, slug + ".trendWindow")
                if data["ledger"]:
                    raise ValueError("Shared empty trend cannot represent an editorial ledger")
                if shared in checked_empty:
                    continue
                checked_empty.add(shared)
            for i, point in enumerate(points):
                last = end - timedelta(days=len(points) - 1 - i)
                first = last - timedelta(days=length - 1)
                path = f"{slug}/{role}/{last}"
                recovered = coverage(last, length)
                check((point["start"], point["end"], point["length"], point["days"]),
                      (str(first), str(last), length, recovered), path + " window")
                if recovered < length or shared is not None:
                    values = dict.fromkeys(AXES)
                    expected_rows = {}
                elif data["mode"] == "demo":
                    expected_rows = {key: r for key, r in allocated(first, last).items()
                                     if ROLES[role].intersection(r["roles"]) and (view["kind"] == "station" or
                                     data["records"]["episode"][r["episode"]]["show"] == slug.split("/", 1)[1])}
                    values = {a: calculate_axis(expected_rows.values(), a, "time", True)["index"] for a in AXES}
                else:
                    # Named historical segment boundaries were not released. Their calendar coverage is checkable.
                    continue
                for axis, value in values.items():
                    check(point[axis], value, path + "." + axis)
                packed = point.get("credits", [])
                if any(value is not None for value in values.values()):
                    check(len(packed), len(expected_rows), path + " window credit count")
                    seen = set()
                    for airing, person, seconds, estimated, original in packed:
                        row = expected_rows[airing, person]
                        seen.add((airing, person))
                        check(seconds, row["seconds"], path + " seconds")
                        check(estimated, row["estimated"], path + " estimated seconds")
                        check(original, row["original"], path + " premiere")
                    check(seen, set(expected_rows), path + " window credits")
                else:
                    check(packed, [], path + " withheld credits")
                verified += 1
    return verified


def verify_selections(filters, rows, complete, audit=None):
    for role, roles in ROLES.items():
        selection = filters[role]
        expected = {key: row for key, row in rows.items() if roles.intersection(row["roles"])}
        published = {(r["airing"], r["person"]): r for r in selection["credits"]}
        check(len(published), len(selection["credits"]), role + " unique credits")
        check(set(published), set(expected), role + " credit identities")
        for key, row in expected.items():
            for field, value in row.items():
                check(published[key][field], value, f"{role}.{key}.{field}")
        result = selection["summary"]
        if role == "externi" and audit is not None:
            check(result["seconds"], audit["minutes"] * 60, "audited seconds")
            check(result["voiceCount"], audit["guests"], "reported guest count")
        else:
            check(result["seconds"], sum(r["seconds"] for r in expected.values()), role + ".seconds")
            check(result["estimated"], sum(r["estimated"] for r in expected.values()), role + ".estimated")
            voices = defaultdict(Fraction)
            for r in expected.values():
                voices[r["person"]] += r["seconds"]
            check(result["voiceCount"], len(voices), role + ".voiceCount")
            check(result["originals"], len({(r["episode"], r["person"]) for r in expected.values() if r["original"]}),
                  role + ".originals")
            check([p for p, _ in result["voices"]], sorted(voices, key=lambda p: (-voices[p], p)), role + ".voices")
            for person, seconds in result["voices"]:
                check(seconds, voices[person], role + "." + person + ".seconds")
            check(result["largestShare"], max(voices.values()) / sum(voices.values())
                  if sum(voices.values()) else None, role + ".largestShare")
        for axis in AXES:
            for weight in ("time", "episode"):
                if audit is not None and role == "externi" and weight == "time":
                    continue
                measure = calculate_axis(expected.values(), axis, weight, complete)
                compare_measure(result["axes"][axis][weight], measure, f"{role}.{axis}.{weight}")


def verify_detail_views(data, station_month, last):
    first = last - timedelta(days=89)
    station_quarter = station_credits(data, midnight(first), midnight(last + timedelta(days=1)))
    available = {d["date"] for d in data["archive"] if d["available"]}
    for slug, view in data["views"].items():
        kind = view["kind"]
        if kind == "station":
            continue
        subject = slug.split("/", 1)[1]
        length = 90 if kind == "show" else 30
        first = last - timedelta(days=length - 1)
        check(view["first"], str(first), slug + ".first")
        complete = all(str(first + timedelta(days=i)) in available for i in range(length))
        selected = {}
        for key, row in (station_quarter if kind == "show" else station_month).items():
            ep = data["records"]["episode"][row["episode"]]
            if ((kind == "person" and row["person"] == subject) or
                (kind == "institution" and row["represents"] == subject) or
                (kind == "show" and ep["show"] == subject) or
                (kind == "journalist" and row["person"] != subject
                 and "presenter" in ep["appearances"].get(subject, {}).get("roles", []))):
                selected[key] = row
        try:
            verify_selections(view["filters"], selected, complete)
        except ValueError as exc:
            raise ValueError(f"{slug}: {exc}") from exc


def verify_interview_seconds(window):
    """Measure consecutive spans once when matched audio is present and no recorded insert is playing."""
    begin, end = window["intro"][1], window["exit"][0]
    events = defaultdict(lambda: [0, 0])
    for kind, spans in enumerate((window["matchedReferenceWindows"], window.get("recordedInsertWindows", []))):
        for left, right in spans:
            if type(left) is not int or type(right) is not int or not begin <= left < right <= end:
                raise ValueError("Interview interval outside the introduction and farewell")
            events[left][kind] += 1
            events[right][kind] -= 1
    previous, matched, inserts, total = begin, 0, 0, 0
    for position, (matches_change, inserts_change) in sorted(events.items()):
        if matched and not inserts:
            total += position - previous
        matched += matches_change
        inserts += inserts_change
        previous = position
    check(window["verifiedCoreSeconds"], total, "interview verifiedCoreSeconds")
    return total


def verify_contribution_corrections(decision):
    if "corrections" not in decision:
        return
    chain = decision["corrections"]
    if not isinstance(chain, list) or not chain:
        raise ValueError("Missing contribution correction history")
    previous = None
    states = {"awaiting", "excluded", "relevant"}
    for change in chain:
        if (not isinstance(change, dict)
                or set(change) != {"fromRevision", "toRevision", "fromStatus", "toStatus", "fromAssessment",
                           "toAssessment", "date", "source", "origin", "ruleVersion", "reason"}
                or type(change["fromRevision"]) is not int or change["fromRevision"] < 1
                or type(change["toRevision"]) is not int or change["toRevision"] != change["fromRevision"] + 1
                or not {change["fromStatus"], change["toStatus"]} <= states
                or any(not isinstance(change[k], str) or not change[k].strip()
                       for k in ("reason", "origin", "ruleVersion"))
                or date.fromisoformat(change["date"]) < date.fromisoformat(decision["date"])
                or not (url := urlsplit(change["source"])).netloc or url.scheme != "https"):
            raise ValueError("Invalid contribution correction")
        if previous is not None:
            check((change["fromRevision"], change["fromStatus"], change["fromAssessment"]),
                  (previous["toRevision"], previous["toStatus"], previous["toAssessment"]), "correction history continuity")
            if change["date"] < previous["date"]:
                raise ValueError("Correction history date order")
        previous = change
    check((previous["toRevision"], previous["toStatus"], previous["toAssessment"], previous["date"],
           previous["origin"], previous["ruleVersion"]),
          (decision["revision"], decision["status"], decision.get("assessment"), decision["reviewedAt"],
           decision["origin"], decision["ruleVersion"]),
          "latest contribution correction")


def verify_assessment_corrections(review):
    if "corrections" not in review:
        return
    chain = review["corrections"]
    if not isinstance(chain, list) or not chain:
        raise ValueError("Missing assessment correction history")
    fields = {"revision", "status", "score", "since", "until"}
    metadata = {"date", "origin", "model", "ruleVersion"}
    previous = None
    for change in chain:
        if (not isinstance(change, dict)
                or set(change) != metadata | {"from", "to", "reason", "source"}
                or any(not isinstance(change[k], str) or not change[k].strip()
                       for k in ("reason", "origin", "model", "ruleVersion", "source"))
                or (witness := urlsplit(change["source"])).scheme != "https"
                or not witness.hostname or witness.username):
            raise ValueError("Invalid assessment correction")
        for snapshot in (change["from"], change["to"]):
            if (not isinstance(snapshot, dict) or set(snapshot) != fields
                    or type(snapshot["revision"]) is not int or snapshot["revision"] < 1):
                raise ValueError("Invalid assessment correction snapshot")
            since = date.fromisoformat(snapshot["since"])
            if snapshot["until"] is not None and date.fromisoformat(snapshot["until"]) <= since:
                raise ValueError("Invalid assessment correction interval")
            status, score = snapshot["status"], snapshot["score"]
            if not (status == "scored" and type(score) is int and score in range(-2, 3)
                    or status in ("insufficient", "disputed") and score is None):
                raise ValueError("Invalid assessment correction score")
        check(change["to"]["revision"], change["from"]["revision"] + 1, "assessment correction revision")
        changed_at = date.fromisoformat(change["date"])
        if previous is not None:
            check(change["from"], previous["to"], "assessment correction continuity")
            if changed_at < date.fromisoformat(previous["date"]):
                raise ValueError("Assessment correction date order")
        previous = change
    check(previous["to"], {field: review[field] for field in fields}, "latest assessment correction")
    check(tuple(previous[field] for field in ("date", "origin", "model", "ruleVersion")),
          tuple(review[field] for field in ("reviewedAt", "origin", "model", "ruleVersion")),
          "latest assessment correction attribution")


def verify_text_reviews(data):
    bundle = data["textReviews"]
    if data["mode"] != "observed" or data["researchWindow"] is not None or data["records"]["entity"]:
        raise ValueError("Text reviews require an observed catalogue without an airtime audit")
    recordings = {item["source"]: item for item in data["broadcasts"]}
    unmatched = set()
    for edition in bundle.get("unmatchedEditions", []):
        source = edition["source"]
        if source in recordings:
            raise ValueError("Duplicate text review edition")
        if (set(edition) - {"programmeCandidates"} != {"source", "creditSource", "date", "show", "topic", "listedGuestCount", "organizations"}
                or not data["first"] <= date.fromisoformat(edition["date"]).isoformat() <= data["last"]
                or not edition["show"] or not edition["topic"]
                or type(edition["listedGuestCount"]) is not int or edition["listedGuestCount"] < 1):
            raise ValueError("Invalid unmatched text review edition")
        for field in ("source", "creditSource"):
            url = urlsplit(edition[field])
            if url.scheme != "https" or not url.netloc:
                raise ValueError("Invalid unmatched edition source")
        if "programmeCandidates" in edition:
            entries = {e["id"]: e for e in (data.get("scheduleEntries") or {}).get(edition["date"], [])}
            candidates = edition["programmeCandidates"]
            if (not isinstance(candidates, list) or not candidates
                    or any(not isinstance(c, dict) or set(c) != {"id", "quote"}
                           or type(c["id"]) is not int or c["id"] not in entries
                           or entries[c["id"]]["title"] != edition["show"]
                           or not isinstance(c["quote"], str) or not c["quote"].strip() for c in candidates)):
                raise ValueError("Invalid programme candidates")
            ids = [c["id"] for c in candidates]
            check(ids, sorted(set(ids), key=lambda slot: entries[slot]["start"]), "programme candidate order")
        unmatched.add(source)
        recordings[source] = edition
    assessments = bundle["assessments"]
    historical = bundle.get("historicalAssessments", {})
    if not isinstance(historical, dict):
        raise ValueError("Invalid historical text assessments")
    if assessments.keys() & historical.keys():
        raise ValueError("Text assessment is duplicated in correction history")
    referenced = set()
    referenced_history = set()
    seen = set()
    for decision in bundle["decisions"]:
        key = decision["recording"], decision["person"], decision["axis"]
        if key in seen or key[2] not in AXES or key[0] not in recordings:
            raise ValueError("Invalid text review identity")
        seen.add(key)
        episode = recordings[key[0]]
        check(decision["source"], episode["creditSource"], "text review source")
        check(decision["date"], episode["date"], "text review edition date")
        check(decision["slots"], [], "unweighted text review slots")
        if "premiereSlot" in decision or not all(decision[k] for k in ("person", "quote", "reason", "author")):
            raise ValueError("Invalid text review evidence")
        verify_contribution_corrections(decision)
        if "historicalAssessments" in bundle:
            for change in decision.get("corrections", ()):
                for reference in (change["fromAssessment"], change["toAssessment"]):
                    if reference is None:
                        continue
                    prior = assessments.get(reference) or historical.get(reference)
                    if prior is None:
                        raise ValueError("Missing historical text assessment")
                    check(prior["axis"], key[2], "historical assessment axis")
                    referenced_history.add(reference)
        assessment = decision.get("assessment")
        if decision["status"] in ("awaiting", "excluded"):
            check(assessment, None, "unscored text review assessment")
            continue
        check(decision["status"], "relevant", "text review status")
        if "assessment" in decision and assessment is None:
            continue
        if assessment not in assessments:
            raise ValueError("Missing linked text assessment")
        referenced.add(assessment)
        review = assessments[assessment]
        check(review["id"], assessment, "text assessment ID")
        check(review["axis"], key[2], "text assessment axis")
        if (review["decision"] != "approved" or review["publishable"] is not True
                or not review["since"] <= decision["date"]
                or review["until"] and decision["date"] >= review["until"]):
            raise ValueError("Text assessment is not approved for this edition")
        if review["organization"] is not None:
            if (decision["capacity"] not in ("politician", "institution")
                    or decision["organization"] != review["organization"]
                    or review["organization"] not in episode["organizations"]):
                raise ValueError("Text assessment organization does not match the edition")
        elif (review["subject"] != decision["subject"]
              or decision["capacity"] not in ("independent", "politician", "public-official", "expert")):
            raise ValueError("Text assessment subject does not match the contribution")
    institutional = {item["id"]: item["name"] for item in data["institutions"]}
    for key in historical.keys() - referenced_history:
        review = historical[key]
        if (not review["organization"] or institutional.get(review["subject"]) != review["organization"]
                or not review["until"] or not review["since"] < review["until"] <= data["last"]
                or review["evidence"]["date"] > data["last"]):
            raise ValueError("Unlinked historical text assessment must have expired and belong to a public institution")
    for assessment_id, review in (assessments | historical).items():
        check(review["id"], assessment_id, "text assessment ID")
        verify_assessment_corrections(review)
        if review["axis"] not in AXES or review["decision"] != "approved" or review["publishable"] is not True:
            raise ValueError("Invalid public text assessment")
        if assessment_id in assessments and assessment_id not in referenced and (
                not review["organization"] or institutional.get(review["subject"]) != review["organization"]
                or max(review["since"], review["evidence"]["date"]) > data["last"]
                or review["until"] and data["last"] >= review["until"]):
            raise ValueError("Unlinked text assessment must belong to a current public institution")
        evidence = json.dumps(review["evidence"], sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        check(sha256(evidence.encode()).hexdigest(), review["evidenceHash"], "text assessment evidence digest")
        if review["status"] == "scored":
            if type(review["score"]) is not int or review["score"] not in range(-2, 3):
                raise ValueError("Invalid text assessment score")
        elif review["status"] not in ("insufficient", "disputed") or review["score"] is not None:
            raise ValueError("Invalid unscored text assessment")
    if not unmatched.issubset({key[0] for key in seen}):
        raise ValueError("Unreviewed edition in the unmatched export")
    return {"decisions": len(seen), "assessments": len(assessments), "unmatchedEditions": len(unmatched)}


def verify_repeat_candidates(matches):
    by_id = {slot["id"]: (edition, slot) for edition, slot in matches}
    for slot_id, (edition, slot) in by_id.items():
        quote = slot.get("programmeQuote")
        if "programmeQuote" in slot and (not isinstance(quote, str) or not quote.strip()):
            raise ValueError(f"Missing programme quotation for {slot_id}")
        if "repeatCandidateOf" not in slot:
            continue
        earlier_edition, earlier = by_id.get(slot["repeatCandidateOf"], (None, {}))
        if (earlier_edition != edition or not quote or earlier.get("programmeQuote") != quote
                or slot["repeat"] is not False
                or instant(earlier["start"]) >= instant(slot["start"])):
            raise ValueError(f"Invalid repeat candidate for {slot_id}")


def verify(data):
    check(data["version"], 1, "version")
    if data["mode"] not in ("observed", "demo"):
        raise ValueError("Unknown release mode")
    first, last = (date.fromisoformat(data[k]) for k in ("first", "last"))
    check((last - first).days + 1, 30, "station window length")
    check([d["date"] for d in data["days"]], [str(first + timedelta(days=i)) for i in range(30)], "schedule dates")
    available = [d for d in data["days"] if d["available"]]
    check(data["recovered"], len(available), "available days")
    check(data["slots"], sum(d["slots"] for d in available) if available else None, "scheduled slots")
    slots = {}
    sources = set()
    for ep in data["broadcasts"]:
        if ep["source"] in sources:
            raise ValueError(f"Duplicate recording {ep['source']}")
        sources.add(ep["source"])
        for slot in ep["slots"]:
            if slot["id"] in slots:
                raise ValueError(f"Duplicate slot {slot['id']}")
            slots[slot["id"]] = (ep, slot)
    verify_repeat_candidates([(ep["source"], slot) for ep, slot in slots.values()])
    summary = {"mode": data["mode"], "first": str(first), "last": str(last), "scheduled": data["slots"],
               "matchedRecordings": len(sources), "matchedAirings": len(slots)}
    station_runs = defaultdict(list)
    for air in data["records"]["airing"].values():
        station_runs[air["station"], air["episode"]].append(air)
    for (station, episode), runs in station_runs.items():
        firsts = [instant(air["start"]) for air in runs if air["kind"] == "first"]
        if len(firsts) > 1 or (firsts and any(instant(air["end"]) <= firsts[0] for air in runs)):
            raise ValueError(f"Conflicting first broadcast for {episode} on {station}")
    measurements = [window for _, slot in slots.values() for window in slot.get("interviewCues", {}).get("windows", [])
                    if "verifiedCoreSeconds" in window or "matchedReferenceWindows" in window]
    summary["interviewMeasurements"] = {"interviews": len(measurements),
                                         "verifiedCoreSeconds": sum(verify_interview_seconds(w) for w in measurements)}
    lower, upper = midnight(first), midnight(last + timedelta(days=1))
    audit = data["researchWindow"]
    if audit is not None:
        check((audit["station"], audit["first"], audit["last"]), (data["station"], str(first), str(last)), "sample window")
        expected_counts = [[d[k] for k in ("date", "slots", "coveredSeconds", "repeatSlots", "unknownRepeatSlots", "missingShowId")]
                           for d in available]
        check(audit["archiveCounts"], expected_counts, "audit schedule provenance")
        check(audit["scheduleDays"], len(available), "audited days")
        check(data["mode"], "observed", "sample mode")
        summary.update(verify_sample(data, slots, lower, upper))
    elif data["airtime"]:
        raise ValueError("Timing ledger has no audit window")
    if "textReviews" in data:
        summary["textReviews"] = verify_text_reviews(data)
    inventory = data.get("programmeInventory")
    if inventory is not None:
        for key, expected in (("scheduled", data["slots"]), ("matched", len(slots)), ("withExternal", audit["airings"])):
            check(sum(row[key] for row in inventory.values()), expected, f"programme inventory {key}")

    if data.get("scheduleEntries") is not None:
        summary["archivedSchedule"] = verify_schedule(data, data["scheduleEntries"], allow_partial=True)
    archive = {row["date"]: row for row in data["archive"]}
    additional_days = []
    for key, item in data.get("additionalSchedules", {}).items():
        day = date.fromisoformat(key)
        if first <= day <= last or not item["entries"]:
            raise ValueError(f"Invalid additional schedule for {key}")
        check(item["schedule"]["date"], key, "additional schedule date")
        check(item["schedule"]["available"], True, "additional schedule availability")
        if key in archive:
            check(item["schedule"], archive[key], f"{key} archived daily counts")
        verify_repeat_candidates([(airing["recording"], airing) for airing in item["airings"]])
        additional_days.append(verify_day(data, day, item["entries"]))
    if additional_days:
        summary["additionalSchedules"] = additional_days
    if data["mode"] == "demo":
        if any("segments" not in a for a in data["records"]["airing"].values()):
            raise ValueError("This earlier demo does not include the segments needed for an independent replay")
        rows = station_credits(data, lower, upper)
        summary["creditBasis"] = "publicSegments"
    else:
        rows = published_credits(data, lower, upper)
        summary["creditBasis"] = "auditedAggregate" if audit is not None else "reportedCredits"
    filters = data["views"]["prehled"]["filters"]
    verify_selections(filters, rows, len(available) == 30, audit)
    if data["mode"] == "demo":
        verify_detail_views(data, rows, last)
    summary["axes"] = {axis: filters["externi"]["summary"]["axes"][axis]["time"]["index"] for axis in AXES}
    summary["verifiedTrendPoints"] = verify_trends(data)
    return summary


def read_url(url):
    request = Request(url, headers={"User-Agent": "SlantIndex-public-verifier/1"})
    with urlopen(request, timeout=20) as response:
        return response.read()


def validate_schedule_entry(row):
    if type(row["id"]) is not int or row["id"] <= 0:
        raise ValueError(f"Invalid schedule slot ID {row['id']!r}")
    if not isinstance(row["title"], str) or not row["title"].strip():
        raise ValueError(f"Missing schedule title for slot {row['id']}")
    if row["repeat"] is not None and type(row["repeat"]) is not bool:
        raise ValueError(f"Invalid repeat flag for slot {row['id']}")
    if row["showId"] is not None and type(row["showId"]) is not int:
        raise ValueError(f"Invalid show ID for slot {row['id']}")


def source_entries(response):
    entries = {}
    rows = response["data"]
    if not isinstance(rows, list) or not rows:
        raise ValueError("Missing or empty source schedule")
    for row in rows:
        check(row["station"], "plus", "source station")
        edition = row.get("edition")
        if edition is None or edition == []:
            show_id = None
        elif isinstance(edition, dict):
            show_id = edition.get("id")
        else:
            raise ValueError(f"Invalid edition for slot {row['id']}")
        entry = dict(id=row["id"], title=row["title"], start=row["since"], end=row["till"],
                     repeat=row.get("repetition"), showId=show_id)
        validate_schedule_entry(entry)
        if entry["id"] in entries:
            check(entry, entries[entry["id"]], f"duplicate source slot {entry['id']}")
        entries[entry["id"]] = entry
    return list(entries.values())


def verify_day(data, day, entries):
    """Reconstruct start counts and clipped elapsed coverage from individual schedule entries."""
    check(data["mode"], "observed", "source comparison mode")
    extra = data.get("additionalSchedules", {}).get(day.isoformat(), {})
    published = next((d for d in data["days"] if d["date"] == day.isoformat() and d["available"]), extra.get("schedule"))
    if not published:
        raise ValueError(f"No recovered schedule for {day} in this edition")
    lower, upper = midnight(day), midnight(day + timedelta(days=1))
    url = f"https://api.rozhlas.cz/data/v2/schedule/day/{day:%Y/%m/%d}/plus.json"
    check(published["source"], url, f"{day} schedule source")
    slots = {}
    for row in entries:
        validate_schedule_entry(row)
        start, end = instant(row["start"]), instant(row["end"])
        if end <= start or start >= upper or end <= lower:
            raise ValueError(f"Source slot outside {day}")
        if row["id"] in slots:
            raise ValueError(f"Duplicate schedule slot {row['id']}")
        slots[row["id"]] = (start, end, row["repeat"], row["showId"])
    starts = [row for row in slots.values() if lower <= row[0] < upper]
    check(published["slots"], len(starts), f"{day} slots")
    check(published["repeatSlots"], sum(row[2] is True for row in starts), f"{day} repeat flags")
    check(published["unknownRepeatSlots"], sum(row[2] is None for row in starts), f"{day} unknown repeat flags")
    check(published["missingShowId"], sum(row[3] is None for row in starts), f"{day} missing show ID")
    last_end, seconds = lower, 0
    for start, end, _, _ in sorted(slots.values(), key=lambda r: r[:2]):
        clipped_end = min(end, upper)
        seconds += max(0, clipped_end - max(start, last_end))
        last_end = max(last_end, clipped_end)
    check(published["coveredSeconds"], seconds, f"{day} covered seconds")
    check(published["secondsInDay"], upper-lower, f"{day} elapsed seconds in day")
    matched = 0
    matched_ids = set()
    for airing in extra.get("airings", []):
        key = airing["id"]
        if key in matched_ids or key not in slots or not (lower <= instant(airing["start"]) < upper):
            raise ValueError(f"Invalid additional recording match {key}")
        matched_ids.add(key)
        check((instant(airing["start"]), instant(airing["end"]), airing["repeat"]), slots[key][:3],
              f"ČRo slot {key}")
        check(airing["schedule"], url, f"ČRo slot {key} schedule source")
        check((airing["externalGuests"], airing["estimatedMinutes"]), (None, None), "additional schedule timing")
        matched += 1
    for episode in data["broadcasts"]:
        for slot in episode["slots"]:
            if lower <= instant(slot["start"]) < upper:
                source = slots.get(slot["id"])
                check((instant(slot["start"]), instant(slot["end"]), slot["repeat"]),
                      source[:3] if source else None, f"ČRo slot {slot['id']}")
                check(slot["source"], url, f"ČRo slot {slot['id']} schedule source")
                matched += 1
    # Excerpts can cross into a different scheduled hour while retaining the original archive URL.
    evidence = [(r["slotId"], r["start"], r["schedule"]) for r in
                (*data.get("excerpts", []), *data.get("stationCues", []))]
    evidence.extend((part["slotId"], part["start"], clip["schedule"]) for clip in data.get("excerpts", [])
                    for segment in clip["segments"] if (part := segment.get("aircheck")))
    for slot_id, start, schedule in evidence:
        if lower <= instant(start) < upper:
            check(slots.get(slot_id, (None,))[0], instant(start), f"ČRo partial audio slot {slot_id}")
            check(schedule, url, f"ČRo partial audio source {slot_id}")
    return {"day": str(day), "scheduled": len(starts), "matched": matched, "coveredSeconds": seconds}


def read_document(location):
    return read_url(location) if location.startswith("https://") else Path(location).read_bytes()


def verify_summary(data, result, summary):
    check(summary["dataSha256"], result["dataSha256"], "data.json SHA-256")
    check(summary["version"], 1, "summary version")
    for key in ("mode", "station"):
        check(summary[key], data[key], "summary " + key)
    check(summary["period"], {"first": data["first"], "last": data["last"], "timeZone": "Europe/Prague"}, "summary period")
    check(summary["schedule"], {"availableDays": data["recovered"], "slots": result["scheduled"]}, "summary schedule")
    check(summary["matched"], {"recordings": result["matchedRecordings"], "airings": result["matchedAirings"]}, "summary matches")
    if "interviewMeasurements" in summary or result["interviewMeasurements"]["interviews"]:
        check(summary["interviewMeasurements"], result["interviewMeasurements"], "summary interview measurements")
    for axis in AXES:
        reading = data["views"]["prehled"]["filters"]["externi"]["summary"]["axes"][axis]["time"]
        check(summary["axes"][axis], {key: reading[key] for key in ("index", "coverage", "reasons")}, "summary " + axis)
    audit = data["researchWindow"]
    check(summary["auditedSample"], None if audit is None else
          {"guests": audit["guests"], "recordings": audit["episodes"], "airings": result["airingsWithExternalGuests"],
           "estimatedMinutes": result["estimatedMinutes"]}, "summary audited sample")


def verify_schedule(data, days, *, allow_partial=False):
    check(data["mode"], "observed", "source comparison mode")
    inventory = defaultdict(lambda: {"scheduled": 0, "matched": 0, "withExternal": 0})
    matched = {slot["id"] for ep in data["broadcasts"] for slot in ep["slots"]}
    external = {row["slotId"] for row in data["airtime"] if row["externalGuests"]}
    available = {d["date"] for d in data["days"] if d["available"]}
    if allow_partial:
        if not days or not set(days).issubset(available):
            raise ValueError("Invalid partial schedule evidence dates")
    else:
        check(set(days), available, "schedule evidence dates")
    verified_matches = 0
    for key, entries in days.items():
        verified_matches += verify_day(data, date.fromisoformat(key), entries)["matched"]
        for row in entries:
            if datetime.fromtimestamp(instant(row["start"]), PRAGUE).date().isoformat() == key:
                title = inventory[row["title"]]
                title["scheduled"] += 1
                title["matched"] += int(row["id"] in matched)
                title["withExternal"] += int(row["id"] in external)
    if data.get("programmeInventory") is not None and set(days) == available:
        check(set(data["programmeInventory"]), set(inventory), "inventory titles from ČRo")
        for title, counts in inventory.items():
            check(data["programmeInventory"][title], counts, "ČRo title " + title)
    return {"days": len(days), "titles": len(inventory), "matched": verified_matches}


def compare_archived(data, days):
    archived = {**(data.get("scheduleEntries") or {}),
                **{key: item["entries"] for key, item in data.get("additionalSchedules", {}).items()}}
    for day, entries in days.items():
        if day not in archived:
            continue
        expected = {r["id"]: r for r in entries}
        saved = {r["id"]: r for r in archived[day]}
        check(set(saved), set(expected), f"{day} source IDs")
        for key, row in expected.items():
            check(saved[key], row, f"{day} source slot {key}")


def compare_programme_text(data, day, response):
    matches = [slot for episode in data["broadcasts"] for slot in episode["slots"]
               if datetime.fromtimestamp(instant(slot["start"]), PRAGUE).date().isoformat() == day]
    matches.extend(data.get("additionalSchedules", {}).get(day, {}).get("airings", []))
    descriptions = {row["id"]: " ".join((row.get("description") or "").split()) for row in response["data"]}
    programme_source = "https://api.rozhlas.cz/data/v2/schedule/day/" + day.replace("-", "/") + "/plus.json"
    for credit in data.get("programmePresenters", {}).get(day, []):
        slot_id, quote = credit["slotId"], credit["quote"]
        check(credit["source"], programme_source, f"ČRo slot {slot_id} presenter source")
        if not credit["name"] or credit["name"] not in quote or quote not in descriptions.get(slot_id, ""):
            raise ValueError(f"ČRo slot {slot_id} programme presenter quotation changed")
    for episode in data.get("textReviews", {}).get("unmatchedEditions", []):
        if episode["date"] == day:
            for candidate in episode.get("programmeCandidates", []):
                slot_id = candidate["id"]
                if candidate["quote"] not in descriptions.get(slot_id, ""):
                    raise ValueError(f"ČRo slot {slot_id} programme candidate quotation changed")
    for slot in matches:
        if quote := slot.get("programmeQuote"):
            description = descriptions.get(slot["id"], "")
            if quote not in description:
                raise ValueError(f"ČRo slot {slot['id']} programme quotation changed")
            if earlier := slot.get("repeatCandidateOf"):
                check(description, descriptions.get(earlier), f"ČRo slot {slot['id']} matching annotation")



def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("release", help="Downloaded data.json or its HTTPS URL")
    cli.add_argument("--summary", help="Also compare the site's summary.json (local file or HTTPS URL)")
    source = cli.add_mutually_exclusive_group()
    source.add_argument("--schedule-dir", type=Path,
                        help="Check every recovered day and the title inventory against saved YYYY-MM-DD.json responses")
    source.add_argument("--day", type=date.fromisoformat, help="Compare a recovered day with the broadcaster")
    cli.add_argument("--schedule-file", type=Path, help="Use a saved ČRo response with --day")
    args = cli.parse_args()
    if args.schedule_file and not args.day:
        cli.error("--schedule-file needs --day")
    try:
        body = read_document(args.release)
        data = json.loads(body)
        result = verify(data)
        result["dataSha256"] = sha256(body).hexdigest()
        if args.summary:
            verify_summary(data, result, json.loads(read_document(args.summary)))
        if args.schedule_dir:
            days = {}
            for day in (d["date"] for d in data["days"] if d["available"]):
                response = json.loads((args.schedule_dir / (day + ".json")).read_bytes())
                days[day] = source_entries(response)
                compare_programme_text(data, day, response)
            result["sourceComparison"] = verify_schedule(data, days)
            compare_archived(data, days)
        if args.day:
            if data["mode"] != "observed" or (str(args.day) not in data.get("additionalSchedules", {})
                    and not any(d["date"] == str(args.day) and d["available"] for d in data["days"])):
                raise ValueError("Choose a recovered day from an observed edition")
            url = f"https://api.rozhlas.cz/data/v2/schedule/day/{args.day:%Y/%m/%d}/plus.json"
            response = json.loads(args.schedule_file.read_bytes()) if args.schedule_file else json.loads(read_url(url))
            entries = source_entries(response)
            result["sourceComparison"] = verify_day(data, args.day, entries)
            compare_archived(data, {str(args.day): entries})
            compare_programme_text(data, str(args.day), response)
    except (OSError, ValueError, KeyError, TypeError, IndexError, ArithmeticError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps({"ok": True, **result}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
