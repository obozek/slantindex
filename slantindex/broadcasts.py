"""Read reviewed episode matches and select the scheduled slots in a release window."""
from datetime import date, datetime
import json
from urllib.parse import urlsplit

from .editorial import require
from .schedule import PRAGUE, source_url, timestamp


RECORDING_HOSTS = {"www.mujrozhlas.cz", "plus.rozhlas.cz"}


def observed_broadcasts(directory, first, last):
    episodes = {}
    seen_slots = set()
    for path in sorted(directory.glob("*.json")):
        for record in json.loads(path.read_text()):
            url = record["source"]
            parts = urlsplit(url)
            require(parts.scheme == "https" and parts.netloc in RECORDING_HOSTS,
                    "Invalid public recording source")
            date.fromisoformat(record["date"])
            meta = {key: record[key] for key in ("source", "show", "date", "topic", "organizations")}
            require(all(isinstance(meta[key], str) and meta[key].strip() for key in ("show", "topic")),
                    "Missing broadcast title")
            if "guestCredits" in record:
                credits = record["guestCredits"]
                require(isinstance(credits, list), "Invalid guest list")
                for credit in credits:
                    require(isinstance(credit, dict) and all(
                        isinstance(credit.get(key), str) and credit[key].strip() for key in ("name", "capacity")
                    ), "Missing guest name or capacity")
                names = {credit["name"].strip() for credit in credits}
                require(len(names) == len(credits), "Duplicate guest credit")
                meta["listedGuestCount"] = len(names)
            if "clips" in record:
                clips = []
                for clip in record["clips"]:
                    media = urlsplit(clip["source"])
                    require(media.scheme == "https" and media.netloc in RECORDING_HOSTS
                            and isinstance(clip["topic"], str) and clip["topic"].strip()
                            and type(clip["archiveSeconds"]) is int and clip["archiveSeconds"] > 0,
                            "Invalid archived clip")
                    clips.append({k: clip[k] for k in ("topic", "source", "archiveSeconds")})
                require(len({c["source"] for c in clips}) == len(clips), "Duplicate archived clip")
                meta["clips"] = clips
            if "creditSource" in record:
                credit_url = urlsplit(record["creditSource"])
                require(credit_url.scheme == "https" and credit_url.netloc in (
                    "radiozurnal.rozhlas.cz", "plus.rozhlas.cz", "www.irozhlas.cz", "www.mujrozhlas.cz"
                ), "Invalid broadcaster credit source")
                meta["creditSource"] = record["creditSource"]
            orgs = meta["organizations"]
            require(isinstance(orgs, list) and all(isinstance(org, str) and org.strip() for org in orgs)
                    and len(set(orgs)) == len(orgs), "Invalid organization credits")
            existing = episodes.setdefault(url, {**meta, "slots": []})
            require({k: v for k, v in existing.items() if k != "slots"} == meta, "Conflicting episode metadata")
            for slot in record["slots"]:
                key = slot["id"]
                require(type(key) is int and key > 0 and key not in seen_slots, "Duplicate or invalid slot ID")
                seen_slots.add(key)
                require(timestamp(slot["end"]) > timestamp(slot["start"])
                        and type(slot["repeat"]) is bool, "Invalid scheduled slot")
                day = datetime.fromisoformat(slot["start"]).astimezone(PRAGUE).date()
                if first <= day <= last:
                    existing["slots"].append({k: slot[k] for k in ("id", "start", "end", "repeat")}
                                             | {"source": source_url(day)})
    result = [ep for ep in episodes.values() if ep["slots"]]
    for ep in result:
        ep["slots"].sort(key=lambda s: timestamp(s["start"]))
    return sorted(result, key=lambda ep: ep["slots"][-1]["start"], reverse=True)
