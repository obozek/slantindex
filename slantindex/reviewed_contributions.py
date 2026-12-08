"""Apply published edition-level decisions to documented guest credits."""
from collections import defaultdict
from datetime import date, datetime
from fractions import Fraction
import hashlib
import json

from .axis_scoring import public_measure
from .editorial import AXES, require, source
from .schedule import PRAGUE, timestamp
from .text_batches import text_batches


def station_premieres(episodes, timings, schedule):
    if not schedule:
        return {}
    entries = {row["id"]: row for day in schedule.values() for row in day}
    candidates = defaultdict(list)
    earliest = {}
    for term in timings:
        key, start = term["recording"], timestamp(term["start"])
        earliest[key] = min(earliest.get(key, start), start)
        if term.get("kind") == "first":
            candidates[key].append(term)
    premieres = {}
    for recording, terms in candidates.items():
        episode = episodes.get(recording)
        if len(terms) != 1 or not episode or not episode.get("creditSource"):
            continue
        term, = terms
        slot = episode["slots"][0]
        entry = entries.get(term["slotId"])
        start = timestamp(slot["start"])
        if (slot["id"] == term["slotId"] and slot["repeat"] is False and entry
                and entry["repeat"] is False
                and timestamp(entry["start"]) == start and timestamp(entry["end"]) == timestamp(slot["end"])
                and earliest.get(recording) == start
                and not any(timestamp(other["start"]) <= start for other in episode["slots"][1:])
                and datetime.fromtimestamp(start, PRAGUE).date().isoformat() == episode["date"]):
            premieres[recording] = slot["id"]
    return premieres


def current_appearances(claims):
    """Resolve append-only corrections before assigning a contribution any weight."""
    editorial_fields = {"previousRevision", "correctionReason", "correctionSource"}
    current = {}
    accepted = {}
    history = defaultdict(list)
    for claim in claims:
        key = tuple(claim[field] for field in ("recording", "date", "person", "axis"))
        prior = current.get(key)
        if "previousRevision" not in claim:
            require(prior is None and not editorial_fields.intersection(claim), "Ambiguous guest decision")
        else:
            revision, previous = claim.get("revision"), claim["previousRevision"]
            require(type(previous) is int and previous > 0 and type(revision) is int and revision == previous + 1,
                    "Invalid contribution revision")
            version = key, revision
            if version in accepted:
                require(accepted[version] == claim, "A contribution revision is immutable")
                continue
            require(prior is not None and prior.get("revision") == previous, "Stale contribution correction")
            require(isinstance(claim.get("correctionReason"), str) and claim["correctionReason"].strip(),
                    "Missing correction reason")
            reviewed_on = date.fromisoformat(claim["reviewedAt"])
            require(reviewed_on >= max(date.fromisoformat(prior["reviewedAt"]), date.fromisoformat(claim["date"])),
                    "Invalid correction date")
            witness = claim.get("correctionSource", claim.get("scopeSource", claim["source"]))
            source(witness, False)
            history[key].append(dict(fromRevision=previous, toRevision=revision,
                fromStatus=prior["status"], toStatus=claim["status"],
                fromAssessment=prior.get("assessment"), toAssessment=claim.get("assessment"),
                date=claim["reviewedAt"], origin=claim["origin"], ruleVersion=claim["ruleVersion"],
                reason=claim["correctionReason"], source=witness))
            accepted[version] = claim
        current[key] = claim
    for key, claim in current.items():
        yield {field: value for field, value in claim.items() if field not in editorial_fields}, history[key]


def current_assessments(records):
    """Keep the original assessment rows and expose only the applicable revision."""
    editorial_fields = {"previousRevision", "correctionReason", "correctionSource"}
    snapshot_fields = ("revision", "status", "score", "since", "until")
    reviews = {}
    history = defaultdict(list)
    accepted = {}
    for record in records:
        review = {key: value for key, value in record.items() if key not in editorial_fields}
        key, revision = review["id"], review["revision"]
        require(type(revision) is int and revision > 0, "Invalid assessment revision")
        version = key, revision
        if version in accepted:
            require(accepted[version] == record, "An assessment revision is immutable")
            continue
        prior = reviews.get(key)
        if "previousRevision" in record:
            previous = record["previousRevision"]
            require(type(previous) is int and previous > 0 and revision == previous + 1,
                    "Invalid assessment revision")
            require(prior is not None and prior["revision"] == previous, "Stale assessment correction")
            require(all(review[field] == prior[field] for field in ("subject", "organization", "axis")),
                    "Assessment correction changes its owner or axis")
            require(isinstance(record.get("correctionReason"), str) and record["correctionReason"].strip(),
                    "Missing assessment correction reason")
            source(record.get("correctionSource"), False)
            require(date.fromisoformat(review["reviewedAt"]) >= date.fromisoformat(prior["reviewedAt"]),
                    "Invalid assessment correction date")
        else:
            require(prior is None and not editorial_fields.intersection(record), "Invalid assessment identity")
        evidence = review["evidence"]
        digest = hashlib.sha256(json.dumps(evidence, ensure_ascii=False, sort_keys=True,
                                           separators=(",", ":")).encode()).hexdigest()
        require(digest == review["evidenceHash"], "Invalid assessment evidence digest")
        require(review["decision"] == "approved" and review["publishable"] is True
                and review["status"] in ("scored", "disputed", "insufficient")
                and ((type(review["score"]) is int and review["score"] in range(-2, 3))
                     if review["status"] == "scored" else review["score"] is None),
                "Unpublishable assessment")
        require(review["axis"] in AXES and all(review[k] for k in (
            "counterevidence", "reason", "subject", "ruleVersion", "origin", "model", "revision")), "Incomplete assessment")
        require(all(evidence[k] for k in ("author", "locator", "quote")), "Incomplete quotation")
        source(evidence["url"], False)
        for day in (review["reviewedAt"], review["since"], evidence["date"]):
            date.fromisoformat(day)
        require(set(review) == {"id", "subject", "organization", "axis", "score", "since", "until", "decision",
                "status", "publishable", "revision", "origin", "model", "ruleVersion", "reviewedAt", "reason",
                "counterevidence", "evidence", "evidenceHash"} and
                set(evidence) == {"author", "date", "url", "quote", "locator"}, "Unexpected public review fields")
        since = date.fromisoformat(review["since"])
        until = date.fromisoformat(review["until"]) if review["until"] else date.max
        require(since < until, "Empty review interval")
        if prior is not None:
            history[key].append({
                "from": {field: prior[field] for field in snapshot_fields},
                "to": {field: review[field] for field in snapshot_fields},
                "date": review["reviewedAt"], "origin": review["origin"], "model": review["model"],
                "ruleVersion": review["ruleVersion"], "reason": record["correctionReason"],
                "source": record["correctionSource"],
            })
        accepted[version] = record
        reviews[key] = review

    intervals = defaultdict(list)
    for key, review in reviews.items():
        intervals[review["subject"], review["axis"]].append(review)
        if history[key]:
            review["corrections"] = history[key]
    for periods in intervals.values():
        periods.sort(key=lambda review: review["since"])
        for earlier, later in zip(periods, periods[1:]):
            require(earlier["until"] and earlier["until"] <= later["since"], "Overlapping assessments")
    return reviews


def reviewed_window(directory, audit, broadcasts, timings, summary, complete, schedule=None, *,
                    public_institutions=(), as_of=None):
    """Validate public episode evidence and apply weights only in an audited window."""
    path = directory / "reviewed-contributions.json"
    if not path.exists():
        return
    bundle = json.loads(path.read_text())
    for batch in text_batches(directory):
        bundle["assessments"].extend(batch.get("assessments", []))
        for claim in batch.get("reviewedAppearances", []):
            bundle["appearances"].append({**{key: value for key, value in claim.items()
                                              if key != "edition"},
                                           "recording": claim["edition"]})
    episodes = {ep["source"]: ep for ep in broadcasts}
    editions_by_credit = defaultdict(list)
    for episode in episodes.values():
        if episode.get("creditSource"):
            editions_by_credit[episode["creditSource"], episode["date"]].append(episode)
    premieres = station_premieres(episodes, timings, schedule)
    reviews = current_assessments(bundle["assessments"])

    decisions = []
    rows = defaultdict(list)
    assigned = defaultdict(Fraction)
    used = set()
    for claim, corrections in current_appearances(bundle["appearances"]):
        recording = claim["recording"]
        ep = episodes.get(recording)
        if ep is None:
            candidates = editions_by_credit.get((recording, claim["date"]), [])
            if not candidates:
                continue
            require(len(candidates) == 1, "Ambiguous edition evidence")
            ep, = candidates
        axis = claim["axis"]
        key = ep["source"], axis, claim["person"]
        require(axis in AXES and key not in used, "Ambiguous guest decision")
        used.add(key)
        require(claim["source"] == ep.get("creditSource") and ep["date"] == claim["date"] and
                all(claim[k] for k in ("person", "quote", "reason", "author", "origin", "ruleVersion", "reviewedAt")),
                "Missing edition evidence")
        source(claim["source"], False)
        review = reviews.get(claim.get("assessment"))
        if claim["status"] in ("excluded", "awaiting"):
            require(claim.get("assessment") is None, "Unscored contribution carries an assessment")
            applied = dict(score=None, status=claim["status"])
        elif claim["status"] == "relevant" and "assessment" in claim and claim["assessment"] is None:
            applied = dict(score=None, status="insufficient")
        else:
            represented = (review and claim["capacity"] in ("politician", "institution")
                           and claim["organization"] == review["organization"] in ep["organizations"])
            personal = (review and claim["capacity"] in ("independent", "politician", "public-official", "expert")
                        and review["organization"] is None and claim.get("subject") == review["subject"])
            require(claim["status"] == "relevant" and review and review["axis"] == axis
                    and review["since"] <= ep["date"] and (not review["until"] or ep["date"] < review["until"])
                    and (represented or personal),
                    f"Assessment does not apply to this appearance: {claim['assessment']} ({axis}, {ep['date']})")
            applied = dict(subject=review["subject"], assessment=review["id"],
                           score=review["score"], status=review["status"])
        slots = {s["id"]: s for s in ep["slots"]}
        require(set(claim) <= {"recording", "date", "person", "subject", "capacity", "organization", "axis", "status",
                "assessment", "source", "scopeSource", "quote", "reason", "author", "revision", "reviewedAt",
                "ruleVersion", "origin", "creditMethod", "participantCount"}, "Unexpected public appearance fields")
        if "scopeSource" in claim:
            source(claim["scopeSource"], False)
        terms = []
        premiere_slot = premieres.get(ep["source"])
        for term in timings:
            if term["recording"] != ep["source"] or not term["externalGuests"]:
                continue
            require(term["slotId"] in slots, "Guest timing required")
            if term["externalGuests"] == 1:
                require("creditMethod" not in claim and "participantCount" not in claim,
                        "Single-guest contribution must use the whole credit")
                divisor = 1
            else:
                require(claim.get("creditMethod") == "equal-share"
                        and claim.get("participantCount") == term["externalGuests"],
                        "Multi-guest contribution requires a published equal-share method")
                divisor = term["externalGuests"]
            slot_key = (axis, term["slotId"])
            share = Fraction(1, divisor)
            assigned[slot_key] += share
            require(assigned[slot_key] <= 1, "Reviewed shares exceed transmission weight")
            terms.append(term["slotId"])
            rows[axis].append(dict(seconds=Fraction(str(term["minutes"]))*60*share, axes={axis: applied},
                                   original=term["slotId"] == premiere_slot,
                                   person=claim["person"], episode=ep["source"]))
        decision = {**claim, "recording": ep["source"], "slots": terms}
        if corrections:
            decision["corrections"] = corrections
        if premiere_slot in terms:
            decision["premiereSlot"] = premiere_slot
        decisions.append(decision)

    if audit is None:
        referenced = {decision.get("assessment") for decision in decisions}
        reviewed_recordings = {decision["recording"] for decision in decisions}
        unmatched = []
        for episode in episodes.values():
            if episode["slots"] or episode["source"] not in reviewed_recordings:
                continue
            edition = {key: episode[key] for key in (
                "source", "creditSource", "date", "show", "topic", "listedGuestCount", "organizations")}
            if candidates := episode.get("programmeCandidates"):
                entries = {entry["id"]: entry for entry in (schedule or {}).get(episode["date"], [])}
                require(all(candidate["id"] in entries and entries[candidate["id"]]["title"] == episode["show"]
                            for candidate in candidates), "Programme candidate does not match the daily schedule")
                edition["programmeCandidates"] = sorted(candidates, key=lambda row: entries[row["id"]]["start"])
            unmatched.append(edition)
        institutions_by_id = {profile["id"]: profile["name"] for profile in public_institutions}
        institutional = {
            key: review for key, review in reviews.items()
            if as_of and review["organization"] and institutions_by_id.get(review["subject"]) == review["organization"]
            and max(review["since"], review["evidence"]["date"]) <= as_of
        }
        expired = {key for key, review in institutional.items() if review["until"] and review["until"] <= as_of}
        public_ids = referenced | (institutional.keys() - expired)
        historical = {key: institutional[key] for key in institutional if key in expired and key not in public_ids}
        for decision in decisions:
            for change in decision.get("corrections", ()):
                for field in ("fromAssessment", "toAssessment"):
                    assessment_id = change[field]
                    review = reviews.get(assessment_id)
                    if review is None:
                        # Do not expose a reference to a review removed from publication.
                        change[field] = None
                        continue
                    require(review["axis"] == decision["axis"], "Historical assessment axis mismatch")
                    if assessment_id not in public_ids:
                        historical[assessment_id] = review
        return {"decisions": decisions,
                "assessments": {key: review for key, review in reviews.items() if key in public_ids},
                "historicalAssessments": historical, "unmatchedEditions": unmatched}

    audit["decisions"] = decisions
    audit["assessments"] = reviews
    for axis, credits in rows.items():
        total = Fraction(str(audit["minutes"]))*60
        remaining = total - sum(c["seconds"] for c in credits)
        require(remaining >= 0, "Reviewed weights exceed the audited total")
        credits.append(dict(seconds=remaining, original=False, person=None, episode=None,
                            axes={axis: dict(status="unclassified", score=None)}))
        reading = public_measure(credits, axis, "time", complete=complete)
        # Review status of the anonymous remainder has not been published.
        reading["reviewed"] = None
        summary["axes"][axis]["time"] = reading
        scored = sum(reading["bins"].values())/60
        audit["approved"][axis].update(scoredMinutes=float(scored), scoredGuests=reading["guests"],
            firstAppearances=reading["appearances"], coverage=float(reading["coverage"]) if reading["eligible"] else None,
            missingMinutes=float(max(0, Fraction(3,5)*reading["eligible"]/60-scored)))
