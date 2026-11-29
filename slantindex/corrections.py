"""Apply an editorial decision locally, then acknowledge it in the private D1 queue."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen
from uuid import UUID

from .archive import connect
from .editorial import KINDS, require, source, write_pack
from .schedule import PRAGUE, STATION

DATABASE_ID = "3035e44a-f8bd-4c79-bf0f-03cdba5f4594"


def apply_change(db, change, reason, allow_identifiable):
    if "pack" in change:
        pack = change["pack"]
        count = 0
        for kind in KINDS:
            for doc in pack.get(kind, []):
                head = db.execute("SELECT revision FROM current_record WHERE kind=? AND id=?",
                                  (kind, doc["id"])).fetchone()
                require(doc["revision"] == (head[0] if head else 0) + 1, "Stale editorial revision")
                count += 1
        require(count, "Empty editorial correction")
        write_pack(db, pack, allow_identifiable=allow_identifiable)
        return
    source(change["source"], False)
    require(type(change["repeat"]) is bool, "Invalid repeat flag")
    slots = db.execute("SELECT day,start_utc,repeat FROM reviewed_broadcast WHERE station=? AND source_id=?",
                       (STATION, change["source_id"])).fetchall()
    starts = [row for row in slots if datetime.fromtimestamp(row["start_utc"], PRAGUE).date().isoformat() == row["day"]]
    # The start day supplies the counted repeat flag. A carryover in a later
    # response may still have the flag from an older version of the schedule.
    repeats = {row["repeat"] for row in (starts or slots)}
    require(len(starts) <= 1 and repeats == {change["previousRepeat"]}, "Stale or missing broadcast")
    db.execute("""INSERT INTO repeat_correction VALUES (?,?,?,?,?)
                  ON CONFLICT(station,source_id) DO UPDATE SET repeat=excluded.repeat,
                  reason=excluded.reason,source_url=excluded.source_url""",
               (STATION, change["source_id"], change["repeat"], reason, change["source"]))


def decide(db, item, decision, reason, change=None, *, allow_identifiable=False):
    require(decision in ("accepted", "rejected") and reason.strip(), "Missing editorial decision")
    require((decision == "accepted") == bool(change), "Acceptance needs a verified change")
    digest = hashlib.sha256(json.dumps(change, sort_keys=True).encode()).hexdigest()
    release = int(item["release"].replace("-", ""))
    values = (item["target"], release, decision, reason, digest)
    with db:
        db.execute("BEGIN IMMEDIATE")
        existing = db.execute("""SELECT target,revision,decision,reason,change_digest
            FROM correction_decision WHERE submission_id=?""", (item["id"],)).fetchone()
        if existing:
            require(tuple(existing) == values, "Conflicting decision on retry")
            return
        if change:
            apply_change(db, change, reason, allow_identifiable)
        db.execute("""INSERT INTO correction_decision
            (submission_id,target,revision,decision,reason,change_digest,decided_at) VALUES (?,?,?,?,?,?,?)""",
                   (item["id"], *values, datetime.now(timezone.utc).isoformat()))


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--db",required=True,type=Path)
    cli.add_argument("submission",type=UUID)
    cli.add_argument("decision",choices=["accepted","rejected"])
    cli.add_argument("--reason",required=True)
    cli.add_argument("--change",type=Path,help="Verified repeat override or a versioned editorial pack")
    cli.add_argument("--allow-identifiable", action="store_true", help="Apply a privately approved real editorial pack")
    args=cli.parse_args()
    if not args.db.is_file():
        cli.error("Use an existing editorial database")
    endpoint=f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CLOUDFLARE_ACCOUNT_ID']}/d1/database/{DATABASE_ID}/query"
    def query(sql,params):
        request=Request(endpoint,data=json.dumps(dict(sql=sql,params=params)).encode(),headers={
            "Content-Type":"application/json","Authorization":"Bearer "+os.environ["CLOUDFLARE_API_TOKEN"]})
        with urlopen(request,timeout=20) as response:
            result=json.load(response)
        require(result["success"] and result["result"][0]["success"], "D1 operation failed")
        return result["result"][0]
    key=str(args.submission)
    items=query("SELECT id,target,release,state FROM submission WHERE id=?",[key])["results"]
    require(len(items)==1, "Unknown submission")
    require(items[0]["state"] in ("pending",args.decision), "Different remote decision exists")
    with closing(connect(args.db)) as db:
        decide(db,items[0],args.decision,args.reason,json.loads(args.change.read_text()) if args.change else None,
               allow_identifiable=args.allow_identifiable)
    updated=query("UPDATE submission SET state=?,closed=coalesce(closed,unixepoch()) WHERE id=? AND state IN ('pending',?)",
                  [args.decision,key,args.decision])
    require(updated["meta"]["changes"]==1,"Decision committed locally. Reconcile the D1 state before closing.")
    print("Local decision committed and private queue acknowledged.")


if __name__=="__main__":
    main()
