"""Versioned, editor-reviewed documents for the source-to-evidence graph."""
from datetime import date
import hashlib
import json
import re
from urllib.parse import urlsplit

from .schedule import timestamp

AXES = ("economic", "cultural")
ROLES = ("guest", "commentator", "staff", "presenter")
FILTERS = {"externi": ("guest", "commentator"), "hoste": ("guest",),
           "komentatori": ("commentator",), "redakce": ("staff",),
           "moderatori": ("presenter",), "vsichni": ROLES}
KINDS = ("entity", "show", "episode", "airing", "assessment")
STATUSES = ("scored", "disputed", "insufficient", "inapplicable", "awaiting")


def require(test, message):
    if not test:
        raise ValueError(message)


def source(value, demo):
    if demo and re.fullmatch(r"#doklad-[a-z0-9-]+", value or ""):
        return
    parts = urlsplit(value or "")
    require(parts.scheme == "https" and parts.hostname and not parts.username, "Invalid evidence URL")


def catalog(db):
    result = {kind: {} for kind in KINDS}
    for row in db.execute("SELECT kind,id,document FROM current_record ORDER BY kind,id"):
        doc = json.loads(row["document"])
        if not doc.get("withdrawn"):
            result[row["kind"]][row["id"]] = doc
    return result


def verify_premieres(airings):
    premieres = {}
    earliest_end = {}
    for air in airings:
        key = (air["station"], air["episode"])
        end = timestamp(air["end"])
        earliest_end[key] = min(earliest_end.get(key, end), end)
        if air["kind"] == "first":
            require(key not in premieres, "Two first broadcasts on one station")
            premieres[key] = timestamp(air["start"])
    for (station, episode), start in premieres.items():
        # Overlapping copies may describe one transmission. A completed earlier
        # airing proves that the later transmission was not the station premiere.
        require(start < earliest_end[station, episode],
                f"Station premiere for {episode} conflicts with an earlier airing on {station}")


def verify(records, demo):
    entities, shows, episodes, airings, assessments = (records[k] for k in KINDS)
    for row in entities.values():
        require(row["type"] in ("person", "institution", "party") and row["name"], "Invalid entity")
    for show in shows.values():
        require(show["name"] and show["genre"], "Missing show description")
    for ep in episodes.values():
        require(ep["show"] in shows and ep["title"], "Unknown show or empty episode title")
        if ep["made"]:
            date.fromisoformat(ep["made"])
        source(ep["source"], demo)
        for person, app in ep["appearances"].items():
            require(entities.get(person, {}).get("type") == "person", "Unknown person")
            require(app["roles"] and set(app["roles"]) <= set(ROLES), "Unknown on-air role")
            capacity = app["capacity"]
            require(capacity in ("independent", "institution", "politician", "unknown"), "Unknown capacity")
            org = app.get("represents")
            if org:
                required = "party" if capacity == "politician" else "institution"
                require(capacity in ("politician", "institution") and
                        entities.get(org, {}).get("type") == required, "Invalid representation")
            for axis, decision in app.get("exclusions", {}).items():
                require(axis in AXES and isinstance(decision, dict), "Invalid appearance exclusion")
                require(all(isinstance(decision.get(k), str) and decision[k].strip()
                            for k in ("reason", "quote", "author", "ruleVersion", "origin")), "Incomplete exclusion")
                date.fromisoformat(decision["date"])
                source(decision["source"], demo)
            source(app["source"], demo)
            require(app["passage"].strip(), "Missing on-air evidence")
    for air in airings.values():
        ep = episodes[air["episode"]]
        require(air["station"] and air["kind"] in ("first", "repeat", "unknown"), "Invalid broadcast")
        start, end = timestamp(air["start"]), timestamp(air["end"])
        require(end > start, "Invalid broadcast length")
        source(air["source"], demo)
        for seg in air["segments"]:
            require(0 <= seg["start"] < seg["end"] <= end-start, "Segment outside broadcast")
            require(set(seg["people"]) <= ep["appearances"].keys(), "Unknown segment participant")
            require(type(seg["estimated"]) is bool and type(seg["complete"]) is bool, "Unknown timing status")
    verify_premieres(airings.values())
    intervals = {}
    for review in assessments.values():
        person = review["subject"]
        require(person in entities and review["axis"] in AXES, "Unknown assessment subject or axis")
        start = date.fromisoformat(review["since"])
        end = date.fromisoformat(review["until"]) if review["until"] else date.max
        require(start < end, "Empty assessment period")
        status = review["status"]
        require(status in STATUSES, "Unknown assessment status")
        score = review.get("score")
        require((type(score) is int and -2 <= score <= 2) if status == "scored" else score is None,
                "Invalid score for status")
        require(review["decision"] in ("approved","rejected","pending"), "Invalid review decision")
        require(type(review["publishable"]) is bool, "Missing publication decision")
        proposal = review["proposal"]
        require(all(proposal.get(k) for k in ("inputHash","model","promptVersion","rationale","confidence")),
                "Incomplete proposal provenance")
        require(re.fullmatch("[a-f0-9]{64}", proposal["inputHash"]), "Invalid proposal hash")
        if review["decision"] == "approved":
            require(review["editor"] and review["reason"] and review["reviewedAt"], "Incomplete editorial decision")
            for a, b in intervals.setdefault((person, review["axis"]), []):
                require(start >= b or end <= a, "Overlapping approved assessments")
            intervals[person, review["axis"]].append((start,end))
            evidence = review.get("evidence")
            if status == "scored" or evidence is not None:
                require(isinstance(evidence, dict) and all(
                    isinstance(evidence.get(k), str) and evidence[k].strip()
                    for k in ("author", "date", "quote", "url")
                ), "Missing score evidence")
                require(isinstance(evidence.get("locator", ""), str), "Invalid evidence locator")
                date.fromisoformat(evidence["date"])
                source(evidence["url"], demo)


def import_pack(db, pack, *, allow_identifiable=False):
    with db:
        db.execute("BEGIN IMMEDIATE")
        write_pack(db, pack, allow_identifiable=allow_identifiable)


def write_pack(db, pack, *, allow_identifiable=False):
    """Append revisions inside the caller's transaction, including its correction decision."""
    require(db.in_transaction, "Editorial writes need an active transaction")
    mode = pack["mode"]
    require(mode in ("demo","observed"), "Unknown collection mode")
    if mode == "observed":
        decision = pack.get("privacyDecision") or {}
        required = ("reference", "controller", "purpose", "lawfulBasis", "retention", "reviewer")
        require(allow_identifiable and all(isinstance(decision.get(k), str) and decision[k].strip()
                                           for k in required), "A documented operator privacy decision is required")
        for assessment in pack.get("assessment", []):
            if assessment.get("withdrawn"):
                continue
            entities = {row["id"]: row for row in pack.get("entity", [])}
            subject = assessment["subject"]
            if subject not in entities:
                saved = db.execute("SELECT document FROM current_record WHERE kind='entity' AND id=?", (subject,)).fetchone()
                require(saved, "Unknown assessment subject")
                entity = json.loads(saved[0])
            else:
                entity = entities[subject]
            if entity["type"] == "person":
                require(assessment.get("personalDecisionReference") and decision.get("sensitiveBasis"),
                        "Missing documented decision for identifiable scoring")
    db.execute("INSERT OR IGNORE INTO collection VALUES (1,?)", (mode,))
    require(db.execute("SELECT mode FROM collection").fetchone()[0] == mode, "Mixed collections")
    for kind in KINDS:
        for doc in pack.get(kind, []):
            key, rev = doc["id"], doc["revision"]
            require(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,90}", key), "Invalid record ID")
            require(type(rev) is int and rev > 0, "Invalid revision")
            payload = json.dumps(doc, ensure_ascii=False, sort_keys=True, separators=(",",":"))
            digest = hashlib.sha256(payload.encode()).hexdigest()
            current = db.execute("SELECT digest FROM editorial_record WHERE kind=? AND id=? AND revision=?",
                                 (kind, key, rev)).fetchone()
            if current:
                require(current[0] == digest, "A revision is immutable")
            else:
                db.execute("INSERT INTO editorial_record VALUES (?,?,?,?,?)", (kind,key,rev,payload,digest))
    verify(catalog(db), mode == "demo")


def match_episode(slot, candidates):
    """Prefer a documented episode reference. The show ID alone never proves a match."""
    if slot.get("episodeId"):
        matches = {r["id"] for r in candidates if r["id"] == slot["episodeId"]}
    else:
        keys = ("show", "start", "duration", "description")
        if not all(slot.get(k) for k in keys):
            return None
        matches = {r["id"] for r in candidates if all(r.get(k) == slot[k] for k in keys)}
    return next(iter(matches)) if len(matches) == 1 else None
