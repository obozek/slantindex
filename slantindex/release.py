"""Build a single public read model from an immutable SQLite read transaction."""
import argparse
from contextlib import closing
from datetime import date, datetime, timedelta
from fractions import Fraction
import json
from pathlib import Path
from urllib.parse import urlsplit
import tempfile
import unicodedata
import re

from .analysis import contributions, publication_reasons, window_rows
from .axis_scoring import apply_exclusions, public_measure, summarize
from .archive import archive_day, connect, dates, snapshot
from .broadcasts import observed_broadcasts, observed_excerpts, observed_station_cues
from .research_window import public_airtime, programme_inventory
from .reviewed_contributions import reviewed_window
from .demo import demo_pack
from .editorial import AXES, FILTERS, catalog, import_pack, require
from .schedule_evidence import additional_schedules, programme_presenters, reviewed_schedules
from .schedule import PRAGUE, STATION, covered_seconds, day_bounds, source_url, timestamp
from .text_batches import text_batches

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / "data/research"
WINDOW = 30
SHOW_WINDOW = 90


def observed_days(directory):
    result = {}
    for path in sorted(directory.glob("????-??.json")):
        for key, row in json.loads(path.read_text()).items():
            result[key] = archive_day(path.stem, key, row)
    return result


def available_days(days, first, last):
    return sum(bool(days.get(str(day), {}).get("available")) for day in dates(first, last))


def rolling(rows, days, first, last, length, roles, scope):
    points = []
    for day in dates(first,last):
        start = day-timedelta(days=length-1)
        recovered = available_days(days, start, day)
        point = dict(end=str(day), start=str(start), days=recovered, length=length,
                     economic=None, cultural=None)
        if recovered == length and rows:
            selected = window_rows(rows,day_bounds(start)[0],day_bounds(day)[1],roles,**scope)
            for axis in AXES:
                result = public_measure(selected,axis,"time")
                point[axis] = result["index"]
            if any(point[axis] is not None for axis in AXES):
                point["credits"] = [[r["airing"], r["person"], r["seconds"], r["estimated"], r["original"]]
                                    for r in selected]
        points.append(point)
    return points


def public_research_window(raw):
    totals = ("guests", "episodes", "airings", "minutes")
    assessment = ("scoredMinutes", "scoredGuests", "firstAppearances", "coverage", "missingMinutes")
    result = {key: raw[key] for key in (*totals, "station", "first", "last", "scheduleDays", "scheduleSlots",
                                        "representedMinutes", "archiveCounts")}
    result["shows"] = {name: {k: row[k] for k in totals} for name, row in raw["shows"].items()}
    result["organizationMinutes"] = {name: float(minutes) for name, minutes in raw["organizationMinutes"].items()}
    for scenario in ("approved", "includingProposals"):
        result[scenario] = {axis: {k: raw[scenario][axis][k] for k in assessment} for axis in AXES}
    return result


def institutions(research_dir, last_document_day):
    profiles = []
    items = json.loads((research_dir / "institutions.json").read_text())
    for batch in text_batches(research_dir):
        items.extend(batch.get("institutions", []))
    for item in items:
        profile = {field: item[field] for field in ("id", "name", "kind", "description", "about", "finding", "publication")}
        profile["example"] = {field: item["example"][field] for field in ("date", "show", "topic", "url")}
        if "logoRules" in item:
            profile["logoRules"] = item["logoRules"]
        if "axisNotes" in item:
            profile["axisNotes"] = [{k: note[k] for k in ("axis", "reason", "date", "document", "url")}
                                    for note in item["axisNotes"] if note["date"] <= last_document_day]
        if "verification" in item:
            note = item["verification"]
            require(date.fromisoformat(note["first"]) <= date.fromisoformat(note["last"]), "Invalid verification period")
            require(urlsplit(note["source"]).scheme == "https" and bool(urlsplit(note["source"]).hostname),
                    "Invalid verification source")
            profile["verification"] = {k: note[k] for k in ("first", "last", "text", "source")}
        profiles.append(profile)
    return profiles


def check_publication(db, approvals):
    """An editor must approve every current revision for both rendered pages and bulk JSON."""
    for row in db.execute("""SELECT kind,id,digest FROM current_record
        WHERE coalesce(json_extract(document,'$.withdrawn'),0)=0
        AND (kind!='assessment' OR (json_extract(document,'$.publishable')=1
             AND json_extract(document,'$.decision')='approved'))"""):
        key = f"{row['kind']}/{row['id']}"
        approval = (approvals or {}).get(key, {})
        require(approval.get("digest") == row["digest"] and
                set(approval.get("formats", [])) == {"pages", "download"} and
                approval.get("reviewer") and approval.get("decisionReference"),
                f"Missing publication approval for {key}")


def build(db, last, mode, monthly, *, approvals=None, research_dir=RESEARCH):
    first = last-timedelta(days=WINDOW-1)
    with db:
        db.execute("BEGIN")
        collection = db.execute("SELECT mode FROM collection").fetchone()
        require(not collection or collection[0] == mode, "Editorial collection differs from build mode")
        require(mode != "demo" or collection, "Demo needs an explicit fixture collection")
        if mode == "observed" and collection:
            check_publication(db, approvals)
        records = catalog(db)
        dates_db = db.execute("SELECT min(day),max(day) FROM schedule_day").fetchone()
        archive = observed_days(monthly) if mode=="observed" else {}
        monthly_archive = dict(archive)
        if dates_db[0]:
            for day in snapshot(db,date.fromisoformat(dates_db[0]),date.fromisoformat(dates_db[1]))["days"]:
                if day["available"]:
                    require(day["source"] == source_url(date.fromisoformat(day["date"])) if mode=="observed"
                            else day["source"].startswith("fixture:"), "Schedule differs from build mode")
                    archive[day["date"]] = day
        if mode=="demo":
            # Each day in this controlled fixture is known. The schedule contains only fixture broadcasts.
            slots = [(timestamp(a["start"]), timestamp(a["end"]), a["kind"])
                     for a in records["airing"].values() if a["station"] == STATION]
            for day in dates(last - timedelta(days=119), last):
                lower, upper = day_bounds(day)
                starts = [kind for start, _, kind in slots if lower <= start < upper]
                archive[str(day)] = dict(
                    date=str(day), available=True, source="#doklad-model", slots=len(starts),
                    repeatSlots=starts.count("repeat"), unknownRepeatSlots=starts.count("unknown"),
                    missingShowId=0, secondsInDay=upper - lower,
                    coveredSeconds=covered_seconds([(a, b) for a, b, _ in slots], lower, upper),
                )
    projections = {}
    if mode == "observed" and not collection:
        projections = reviewed_schedules(research_dir, first, last, monthly_archive,
                                         include_outside=str(last) == max(archive, default=None))
        # A newer import or an accepted correction takes precedence over a published projection.
        projections = {key: item for key, item in projections.items()
                       if key not in archive or archive[key] == item["schedule"]}
        archive.update({key: item["schedule"] for key, item in projections.items() if str(first) <= key <= str(last)})
    rows = apply_exclusions(contributions(records, STATION), records)
    lower,upper = day_bounds(first)[0],day_bounds(last)[1]
    history_start = max(last-timedelta(days=730-1),min([first]+[date.fromisoformat(k) for k in archive if k <= str(last)]))
    available = [archive[str(d)] for d in dates(first,last) if str(d) in archive]
    month_days=[archive.get(str(d),dict(date=str(d),available=False,source=None)) for d in dates(first,last)]
    active_airings = {r["airing"] for r in window_rows(rows,lower,upper,("guest","commentator","presenter","staff"))}
    research_window = None
    research_path = research_dir / "windows" / f"{last}.json"
    if mode == "observed" and not collection and research_path.is_file():
        checked = json.loads(research_path.read_text())
        # A corrected archive must not silently inherit a previous audit's denominator.
        if (checked["station"] == STATION and checked["first"] == str(first) and checked["last"] == str(last)
                and checked["scheduleDays"] == len(available)
                and checked["archiveCounts"] == [[day["date"], day["slots"], day["coveredSeconds"],
                        day["repeatSlots"], day["unknownRepeatSlots"], day["missingShowId"]] for day in available]):
            research_window = public_research_window(checked)
    scopes = [("prehled", "station", "Český rozhlas Plus", {})]
    scopes.extend(("porad/"+k, "show",v["name"],{"show":k}) for k,v in records["show"].items())
    broadcast_path = research_dir / "broadcasts"
    review_editions = observed_broadcasts(
        broadcast_path, first, last, include_untimed=not collection and research_window is None,
    ) if mode == "observed" else []
    observed = [episode for episode in review_editions if episode["slots"]]
    reviewed_shows = {}
    if mode == "observed" and not collection:
        by_title = {title: [] for title in (research_window or {}).get("shows", {})}
        for episode in observed_broadcasts(broadcast_path, last - timedelta(days=SHOW_WINDOW-1), last):
            by_title.setdefault(episode["show"], []).append(episode)
        for title, episodes in sorted(by_title.items()):
            ascii_name = unicodedata.normalize("NFKD", title).encode("ascii","ignore").decode().lower()
            key = "porad/" + re.sub("[^a-z0-9]+", "-", ascii_name).strip("-")
            require(key not in reviewed_shows, "Ambiguous show slug")
            scopes.append((key, "show", title, {}))
            reviewed_shows[key] = episodes
    empty_trends = {}
    hosts = {p for row in rows for p in row["journalists"]}
    for k,v in records["entity"].items():
        if v["type"]=="person":
            scopes.append(("osoba/"+k,"person",v["name"],{"person":k}))
            if k in hosts:
                scopes.append(("novinar/"+k,"journalist",v["name"],{"journalist":k}))
        else:
            scopes.append(("instituce/"+k,"institution",v["name"],{"institution":k}))
    views = {}
    for slug,kind,title,scope in scopes:
        length = SHOW_WINDOW if kind == "show" else WINDOW
        window_first = last - timedelta(days=length - 1)
        complete = available_days(archive, window_first, last) == length
        filters = {}
        for f,roles in FILTERS.items():
            selected = window_rows(rows,day_bounds(window_first)[0],upper,roles,**scope)
            filters[f] = {"summary":summarize(selected, complete=complete), "credits":selected}
            if kind in ("station", "show"):
                if rows:
                    filters[f]["trend"] = rolling(rows, archive, history_start, last, length, roles, scope)
                else:
                    if length not in empty_trends:
                        empty_trends[length] = rolling([], archive, history_start, last, length, (), {})
                    filters[f]["trendWindow"] = length
        views[slug] = dict(kind=kind,title=title,first=str(window_first),filters=filters)
        if slug in reviewed_shows:
            views[slug]["recordings"] = reviewed_shows[slug]
        if kind=="journalist":
            own = window_rows(rows,lower,upper,("staff",),person=scope["journalist"])
            views[slug]["commentary"] = own
    if research_window:
        # The audited aggregate has a measured denominator even while its underlying names stay private.
        sample = views["prehled"]["filters"]["externi"]["summary"]
        seconds = Fraction(str(research_window["minutes"])) * 60
        sample.update(seconds=seconds, estimated=seconds, voiceCount=research_window["guests"], originals=None)
        for axis in AXES:
            audited = research_window["approved"][axis]
            require(audited["scoredMinutes"] == 0,
                    "A graded aggregate needs public score bins and evidence before publication")
            reading = sample["axes"][axis]["time"]
            reading.update(total=seconds, eligible=seconds, missing={"unclassified":seconds}, reviewed=None, coverage=audited["coverage"], guests=audited["scoredGuests"],
                           appearances=audited["firstAppearances"])
            reading["reasons"] = publication_reasons(reading["guests"], reading["appearances"], reading["coverage"])
            if len(available) < WINDOW:
                reading["reasons"].append("schedule")
            require(reading["reasons"], "Publishable aggregate requires graded minute bins and evidence")
    public = {}
    for kind in ("show","entity","episode","airing"):
        fields={"show":("id","name","genre"),"entity":("id","type","name"),
                "episode":("id","title","made","source","show","appearances"),
                "airing":("id","episode","start","end","kind","station","source")}[kind]
        public[kind]={k:{f:v[f] for f in fields} for k,v in records[kind].items()}
    # Only explicitly public fields cross the boundary. Proposals and editorial notes stay private.
    public["assessment"] = {}
    for key, assessment in records["assessment"].items():
        if not assessment["publishable"] or assessment["decision"] != "approved":
            continue
        entry = {field: assessment[field] for field in (
            "subject", "axis", "status", "reason", "since", "until", "revision", "reviewedAt"
        )}
        entry["score"] = assessment.get("score")
        evidence = assessment.get("evidence")
        entry["evidence"] = {field: evidence[field] for field in (
            "author", "date", "quote", "url", "locator"
        ) if field in evidence} if evidence else None
        public["assessment"][key] = entry
    public["episode"]={k:dict(v,appearances={p:{f:a.get(f) for f in ("roles","capacity","represents","source","passage")}
        | ({"exclusions": {axis: {k: decision[k] for k in ("reason", "quote", "author", "date", "ruleVersion", "origin", "source")}
                                  for axis, decision in a["exclusions"].items()}} if a.get("exclusions") else {})
        for p,a in v["appearances"].items()}) for k,v in public["episode"].items()}
    # Existing approvals cover credited totals. Only the fictional example exposes individual segment boundaries.
    if mode == "demo":
        for key, air in public["airing"].items():
            air["segments"] = [{field: segment[field] for field in ("start", "end", "people", "complete", "estimated")}
                               for segment in records["airing"][key]["segments"]]
    # Display the organization's own source in the directory, independently of editorial decisions.
    position_sources = []
    if mode == "observed":
        for item in json.loads((research_dir / "organization-proposals.json").read_text()):
            if item["since"] <= str(last) and (not item.get("until") or str(last) < item["until"]):
                evidence = item["evidence"]
                position_sources.append(dict(organization=item["organization"], axis=item["axis"],
                                             **{k: evidence[k] for k in ("date", "quote", "url", "locator")}))
    airtime = public_airtime(research_window, research_dir, observed)
    schedule_entries = {key: item["entries"] for key, item in projections.items() if str(first) <= key <= str(last)} or None
    extra_days = additional_schedules(research_dir, projections, first, last)
    institution_profiles = institutions(research_dir, max([str(last), *extra_days])) if mode == "observed" else []
    presenters = programme_presenters(research_dir, projections) if projections else {}
    text_reviews = None
    if mode == "observed" and not collection:
        text_reviews = reviewed_window(research_dir, research_window, review_editions, airtime,
                                       sample if research_window else None,
                                       len(available) == WINDOW, schedule_entries,
                                       public_institutions=institution_profiles, as_of=str(last))
    full_evidence = schedule_entries if schedule_entries and len(schedule_entries) == len(available) else None
    return dict(version=1,mode=mode,station=STATION,first=str(first),last=str(last),days=month_days,
                positionSources=position_sources, airtime=airtime,
                scheduleEntries=schedule_entries,
                **({"programmePresenters": presenters} if presenters else {}),
                **({"additionalSchedules": extra_days} if extra_days else {}),
                **({"textReviews": text_reviews} if text_reviews and
                   (text_reviews["decisions"] or text_reviews["assessments"]) else {}),
                programmeInventory=programme_inventory(research_window, research_dir, observed, airtime, full_evidence),
                researchWindow=research_window, emptyTrends=empty_trends,
                archive=list(sorted((d for d in archive.values() if d["date"]<=str(last)),key=lambda d:d["date"])),
                recovered=len(available),slots=sum(d["slots"] for d in available) if available else None,
                repeats=sum(d["repeatSlots"] for d in available) if available else None,
                coveredSeconds=sum(d["coveredSeconds"] for d in available) if available else None,
                knownBroadcasts=len(active_airings),views=views,records=public,
                broadcasts=observed,
                stationCues=observed_station_cues(research_dir / "airtime", first, last) if mode == "observed" else [],
                excerpts=observed_excerpts(research_dir / "excerpts", first, last) if mode == "observed" else [],
                institutions=institution_profiles,
                ledger={r["airing"]+"/"+r["person"]:dict(axes=r["axes"], roles=r["roles"],
                        seconds=sum((Fraction(b-a,n) for a,b,n,e in r["spans"]), Fraction()),
                        estimated=sum((Fraction(b-a,n) for a,b,n,e in r["spans"] if e), Fraction()))
                        for r in rows})


def json_value(value):
    if isinstance(value,Fraction):
        return float(value)
    raise TypeError(type(value).__name__)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--mode",choices=["demo","observed"],default="observed")
    cli.add_argument("--db",type=Path)
    cli.add_argument("--approvals", type=Path, help="Private revision approvals for named observed output")
    period = cli.add_mutually_exclusive_group()
    period.add_argument("--to", type=date.fromisoformat)
    period.add_argument("--latest-archived", action="store_true",
                        help="End on the newest completed day in the versioned schedule archive")
    cli.add_argument("--months",type=Path,default=ROOT/"data/archive")
    cli.add_argument("--research-dir", type=Path, default=RESEARCH,
                     help="Directory containing the reviewed public research bundle")
    cli.add_argument("--out",type=Path,default=ROOT/"site/src/generated/release.json")
    args=cli.parse_args()
    today = datetime.now(PRAGUE).date()
    if args.latest_archived:
        if args.mode != "observed" or args.db:
            cli.error("--latest-archived requires the observed monthly archive")
        completed = [d for d in observed_days(args.months) if d < today.isoformat()]
        if not completed:
            cli.error("The archive has no completed days")
        args.to = date.fromisoformat(max(completed))
    elif args.to is None:
        args.to = today - timedelta(days=1)
    require(args.to < today, "A release ends on a completed Prague day")
    if args.db and not args.db.is_file():
        cli.error("Database does not exist")
    if args.db and (args.out.resolve() == args.db.resolve()
                    or (args.out.exists() and args.out.samefile(args.db))):
        cli.error("Choose an output path distinct from the database")
    with closing(connect(args.db or ":memory:")) as db:
        if args.mode=="demo" and not args.db:
            import_pack(db,demo_pack(args.to))
        approvals = json.loads(args.approvals.read_text()) if args.approvals else None
        output=build(db,args.to,args.mode,args.months,approvals=approvals,research_dir=args.research_dir)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile("w",dir=args.out.parent,delete=False) as file:
        json.dump(output,file,ensure_ascii=False,default=json_value,separators=(",",":"),allow_nan=False)
    Path(file.name).replace(args.out)
    print(f"{args.mode}: {output['first']} to {output['last']}, {output['recovered']} recovered days")


if __name__=="__main__":
    main()
