"""Read reviewed episode matches and select the scheduled slots in a release window."""
from datetime import date, datetime
import json
import math
from pathlib import Path
import re
from urllib.parse import urlsplit

from .editorial import require
from .schedule import PRAGUE, source_url, timestamp


RECORDING_HOSTS = {"www.mujrozhlas.cz", "plus.rozhlas.cz"}


def checked_audio(audio):
    url = urlsplit(audio["url"])
    broadcaster_media = url.netloc in {"croaod.cz", "portal.rozhlas.cz"} or (
        url.netloc == "www.irozhlas.cz" and re.fullmatch(r"/sites/default/files/audios/[0-9a-f]{32}\.mp3", url.path))
    require(url.scheme == "https" and broadcaster_media
            and re.fullmatch(r"[0-9a-f]{64}", audio["sha256"]), "Invalid evidence recording")
    return {"url": audio["url"], "sha256": audio["sha256"]}


def check_cue_pair(intro, exit_cue):
    for pair in (intro, exit_cue):
        require(isinstance(pair, list) and len(pair) == 2 and all(type(s) is int for s in pair)
                and 0 <= pair[0] < pair[1], "Invalid interview cue window")
    require(intro[1] <= exit_cue[0], "Interview ends before its introduction")


INTERVIEW_ROLES = {"external_guest", "station_reporter", "station_analyst", "station_commentator",
                   "station_correspondent", "station_collaborator", "former_station_correspondent", "concert_presenter"}


def confirmed_seconds(intervals, start, end):
    """Length of the union of verified reference intervals inside the interview."""
    seconds = 0
    cursor = start
    for a, b in intervals:
        right = min(b, end)
        seconds += max(0, right - max(cursor, a))
        cursor = max(cursor, right)
    return seconds


def recording_interview_cues(block, credit_source):
    require(credit_source and block.get("creditSource") == credit_source, "Mismatched interview credit source")
    audio = checked_audio(block["recording"])
    pairs = {}
    inserts = {}
    for appearance in block["appearances"]:
        if appearance["appearance"] != "interview" or "exitCue" not in appearance:
            continue
        intro, exit_cue = appearance["introCue"], appearance["exitCue"]
        check_cue_pair(intro, exit_cue)
        key = (*intro, *exit_cue)
        roles = pairs.setdefault(key, set())
        for insert in appearance.get("recordedInsertWindows", []):
            require(isinstance(insert, list) and len(insert) == 2 and all(type(t) is int for t in insert)
                    and intro[1] <= insert[0] < insert[1] <= exit_cue[0], "Invalid recorded insert")
            inserts.setdefault(key, set()).add(tuple(insert))
        role = appearance.get("editorialRole")
        if role in INTERVIEW_ROLES:
            roles.add(role)
    require(pairs, "Missing paired interview cues")
    matches = block.get("audioMatch", {}).get("intervals")
    if matches is not None:
        aircheck = checked_audio(block["aircheck"])
        intervals = sorted((i["referenceStart"], i["referenceEnd"]) for i in matches)
        require(all(type(a) is int and type(b) is int and 0 <= a < b for a, b in intervals),
                "Invalid interview match")
    windows = []
    for (a, b, c, d), roles in sorted(pairs.items()):
        window = {"intro": [a, b], "exit": [c, d]}
        if roles:
            window["roles"] = sorted(roles)
        gaps = sorted(inserts.get((a, b, c, d), ()))
        if gaps:
            require(all(left[1] <= right[0] for left, right in zip(gaps, gaps[1:])), "Overlapping recorded inserts")
            window["recordedInsertWindows"] = [list(gap) for gap in gaps]
        if matches is not None:
            # Publish the inputs in archive time. Matches may overlap after an edit or repeat.
            window["aircheck"] = aircheck
            window["matchedReferenceWindows"] = [[max(b, left), min(c, right)] for left, right in intervals
                                                  if max(b, left) < min(c, right)]
            window["verifiedCoreSeconds"] = confirmed_seconds(intervals, b, c) - sum(
                confirmed_seconds(intervals, start, end) for start, end in gaps)
        windows.append(window)
    return {"audio": audio["url"], "sha256": audio["sha256"], "windows": windows}


def interview_cues(block, credit_source):
    cues = recording_interview_cues(block, credit_source)
    for part in block.get("continuations", []):
        require(part["slotId"] == block["slotId"], "Mismatched continuation airing")
        extra = recording_interview_cues(part, credit_source)
        require(extra["sha256"] != cues["sha256"], "Continuation duplicates the main recording")
        recording = {"url": extra["audio"], "sha256": extra["sha256"]}
        cues["windows"].extend(dict(window, recording=recording) for window in extra["windows"])
    return cues


def clip_credits(record, directory, bundles):
    """Join the on-air announcement to its specific edition and standalone clip."""
    name = record["clipCreditFile"]
    require(isinstance(name, str) and Path(name).name == name and name.endswith(".json"), "Invalid clip credit file")
    if name not in bundles:
        bundle = json.loads((directory / name).read_text())
        editions = {e["source"]: e for e in bundle["editions"]}
        require(len(editions) == len(bundle["editions"]), "Duplicate edition in clip evidence")
        bundles[name] = (bundle["show"], editions, bundle.get("authorRoles", {}))
    show, editions, author_roles = bundles[name]
    edition = editions.get(record["source"])
    require(show == record["show"] and edition and edition["date"] == record["date"], "Mismatched clip edition")
    audio = checked_audio(edition["audio"])
    result = {}
    catalog_topics = {item["source"]: item.get("topic") for item in record["clips"]}
    for clip in edition["clips"]:
        credit = clip.get("onAirCredit", {})
        cues = []
        if "capacityCue" in credit:
            cues.append(("capacity", credit["capacityCue"]))
        if "speaker" in credit:
            require(isinstance(credit["speaker"], str) and credit["speaker"].strip()
                    and credit["speakerCues"], "Missing speaker evidence")
            kind = "author" if credit["speaker"] == clip["author"] else "reader"
            cues.extend((kind, window) for window in credit["speakerCues"])
        for _, window in cues:
            require(isinstance(window, list) and len(window) == 2 and all(type(t) is int for t in window)
                    and 0 <= window[0] < window[1], "Invalid clip credit window")
        require(clip["source"] not in result, "Duplicate clip credit")
        bounds = [i["edition"] for i in clip.get("intervals", [])]
        for window in bounds:
            require(isinstance(window, list) and len(window) == 2
                    and all(type(t) in (int, float) and math.isfinite(t) for t in window)
                    and 0 <= window[0] < window[1], "Invalid matched edition window")
        windows = []
        for a, b in sorted(bounds):
            if windows and a <= windows[-1][1]:
                windows[-1][1] = max(windows[-1][1], b)
            else:
                windows.append([a, b])
        result[clip["source"]] = dict(creditCues=[{"kind": kind, "window": w} for kind, w in cues],
                                      editionWindows=windows)
        conflict = clip.get("announcementConflict")
        if conflict is not None:
            announced = conflict["announcedTopic"]
            require(isinstance(announced, str) and announced.strip() and announced != conflict["recordedTopic"]
                    and conflict["recordedTopic"] == catalog_topics.get(clip["source"]), "Mismatched announced topic")
            intro, end, content = (conflict[k] for k in ("introCue", "outroCue", "contentCue"))
            check_cue_pair(intro, end)
            check_cue_pair(content, end)
            require(intro[0] <= content[0] and any(min(b, content[1]) - max(a, content[0]) >= 8
                    for a, b in windows), "No matched audio for the topic discrepancy")
            result[clip["source"]]["announcementConflict"] = dict(announcedTopic=announced, intro=intro,
                                                                  exit=end, content=content)
        author_role = author_roles.get(clip.get("author"))
        if author_role is not None:
            role, source = author_role["role"], author_role["source"]
            target = urlsplit(source)
            require(role in {"station_commentator", "external_commentator"} and target.scheme == "https"
                    and target.hostname, "Invalid commentary author role evidence")
            result[clip["source"]]["authorRole"] = dict(role=role, source=source)
    require(set(result) == {c["source"] for c in record["clips"]}, "Clip list differs from credit evidence")
    return audio, result


def observed_broadcasts(directory, first, last, *, include_untimed=False):
    episodes = {}
    scheduled_recordings = set()
    seen_slots = set()
    cue_files = {}
    credit_files = {}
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
            if "guestCredits" in record or "unnamedGuestCount" in record:
                credits = record.get("guestCredits", [])
                require(isinstance(credits, list), "Invalid guest list")
                for credit in credits:
                    require(isinstance(credit, dict) and all(
                        isinstance(credit.get(key), str) and credit[key].strip() for key in ("name", "capacity")
                    ), "Missing guest name or capacity")
                names = {credit["name"].strip() for credit in credits}
                require(len(names) == len(credits), "Duplicate guest credit")
                unnamed = record.get("unnamedGuestCount", 0)
                require(type(unnamed) is int and unnamed >= 0 and
                        (unnamed == 0 or bool(record.get("creditSource"))),
                        "Invalid count of unnamed guest credits")
                meta["listedGuestCount"] = len(names) + unnamed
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
                if "clipCreditFile" in record:
                    audio, evidence = clip_credits(record, directory.parent / "airtime", credit_files)
                    meta["creditAudio"] = audio
                    for clip in clips:
                        clip.update(evidence[clip["source"]])
                meta["clips"] = clips
            if "creditSource" in record:
                credit_url = urlsplit(record["creditSource"])
                require(credit_url.scheme == "https" and credit_url.netloc in (
                    "radiozurnal.rozhlas.cz", "dvojka.rozhlas.cz", "plus.rozhlas.cz", "www.irozhlas.cz", "www.mujrozhlas.cz"
                ), "Invalid broadcaster credit source")
                meta["creditSource"] = record["creditSource"]
            orgs = meta["organizations"]
            require(isinstance(orgs, list) and all(isinstance(org, str) and org.strip() for org in orgs)
                    and len(set(orgs)) == len(orgs), "Invalid organization credits")
            if "programmeCandidates" in record:
                candidates = record["programmeCandidates"]
                require(not record["slots"] and isinstance(candidates, list) and candidates
                        and all(isinstance(candidate, dict) and set(candidate) == {"id", "quote"}
                                and type(candidate["id"]) is int and candidate["id"] > 0
                                and isinstance(candidate["quote"], str) and candidate["quote"].strip()
                                for candidate in candidates)
                        and len({candidate["id"] for candidate in candidates}) == len(candidates),
                        "Invalid programme candidates for an unmatched edition")
                meta["programmeCandidates"] = candidates
            existing = episodes.setdefault(url, {**meta, "slots": []})
            require({k: v for k, v in existing.items() if k != "slots"} == meta, "Conflicting episode metadata")
            slot_by_id = {slot["id"]: slot for slot in record["slots"]}
            for slot in record["slots"]:
                scheduled_recordings.add(url)
                key = slot["id"]
                require(type(key) is int and key > 0 and key not in seen_slots, "Duplicate or invalid slot ID")
                seen_slots.add(key)
                require(timestamp(slot["end"]) > timestamp(slot["start"])
                        and type(slot["repeat"]) is bool, "Invalid scheduled slot")
                day = datetime.fromisoformat(slot["start"]).astimezone(PRAGUE).date()
                if "programmeQuote" in slot:
                    quote = slot["programmeQuote"]
                    require(isinstance(quote, str) and quote.strip(), "Missing programme match quotation")
                if "repeatCandidateOf" in slot:
                    earlier = slot_by_id.get(slot["repeatCandidateOf"])
                    require(earlier and not slot["repeat"] and slot.get("programmeQuote")
                            and slot["programmeQuote"] == earlier.get("programmeQuote")
                            and day == datetime.fromisoformat(earlier["start"]).astimezone(PRAGUE).date()
                            and timestamp(earlier["start"]) < timestamp(slot["start"]),
                            "Invalid repeat candidate")
                if first <= day <= last:
                    public = {k: slot[k] for k in ("id", "start", "end", "repeat")}
                    public["source"] = source_url(day)
                    for field in ("programmeQuote", "repeatCandidateOf"):
                        if field in slot:
                            public[field] = slot[field]
                    if "interviewCueFile" in slot:
                        name = slot["interviewCueFile"]
                        require(isinstance(name, str) and Path(name).name == name and name.endswith(".json"),
                                "Invalid interview cue filename")
                        if name not in cue_files:
                            blocks = json.loads((directory.parent / "airtime" / name).read_text())["blocks"]
                            cue_files[name] = {block["slotId"]: block for block in blocks}
                            require(len(cue_files[name]) == len(blocks), "Duplicate slot in interview cue file")
                        require(key in cue_files[name], "No interview cues for this slot")
                        public["interviewCues"] = interview_cues(cue_files[name][key], meta.get("creditSource"))
                    existing["slots"].append(public)
    matched = [ep for ep in episodes.values() if ep["slots"]]
    for ep in matched:
        ep["slots"].sort(key=lambda s: timestamp(s["start"]))
    matched.sort(key=lambda ep: ep["slots"][-1]["start"], reverse=True)
    if not include_untimed:
        return matched
    return matched + [
        ep for ep in episodes.values()
        if ep["source"] not in scheduled_recordings and ep.get("listedGuestCount")
        and ep.get("creditSource") and str(first) <= ep["date"] <= str(last)
    ]


def excerpt_aircheck_windows(matches, start, end):
    """Project only measured parts of the archive core onto the station recording."""
    windows = []
    for match in matches:
        if "aircheckStart" not in match:
            continue
        a, b = match["referenceStart"], match["referenceEnd"]
        target, finish = match["aircheckStart"], match["aircheckEnd"]
        require(all(type(t) in (int, float) and math.isfinite(t) and t >= 0 for t in (target, finish))
                and abs((finish - target) - (b - a)) < 1e-6, "Invalid aircheck interval")
        left, right = max(a, start), min(b, end)
        if left < right:
            windows.append([round(target + left - a, 1), round(target + right - a, 1)])
    merged = []
    for left, right in sorted(windows):
        if merged and left <= merged[-1][1]:
            merged[-1][1] = max(right, merged[-1][1])
        else:
            merged.append([left, right])
    return merged


STATION_KINDS = {"external_interview", "interview", "excerpt", "press_review", "station_correspondent", "station_reporter",
                 "station_commentary", "station_book_review", "station_collaborator", "station_analyst", "station_report"}


def station_segments(appearances, joint_interviews):
    """Select paired cues in the hour and count an explicitly documented joint interview once."""
    windows = set()
    for item in appearances:
        if "introCue" not in item or "exitCue" not in item:
            continue
        kind, intro, end = item["appearance"], item["introCue"], item["exitCue"]
        require(kind in STATION_KINDS, "Unknown station contribution kind")
        check_cue_pair(intro, end)
        windows.add((kind, *intro, *end))
    for joint in joint_interviews:
        intro, end = joint["introCue"], joint["exitCue"]
        check_cue_pair(intro, end)
        found = set()
        for item in appearances:
            if item.get("name") in joint["participants"] and item.get("appearance") == "interview" and item.get("exitCue") == end:
                a, b = item["introCue"]
                require(intro[0] <= a < b <= intro[1], "Joint introduction misses a participant")
                windows.discard(("interview", a, b, *end))
                found.add(item["name"])
        require(len(found) >= 2 and found == set(joint["participants"]), "Mismatched joint participants")
        windows.add(("joint_interview", *intro, *end))
    return [dict(kind=kind, intro=[a, b], exit=[c, d])
            for kind, a, b, c, d in sorted(windows, key=lambda w: (w[1:], w[0]))]


def observed_station_cues(directory, first, last):
    hours = {}
    for path in sorted(directory.glob("*.json")):
        document = json.loads(path.read_text())
        for block in document.get("blocks", []):
            direct = block.get("appearanceTimebase") == "station_hour"
            appearances = block.get("appearances" if direct else "hourAppearances", [])
            if not appearances:
                continue
            start = block["scheduledStart"]
            local = datetime.fromtimestamp(timestamp(start), PRAGUE)
            day = local.date()
            if not first <= day <= last:
                continue
            audio = checked_audio(block["aircheck"])
            require(audio["url"] == f"https://croaod.cz/download/audiolog/plus/{local:%Y/%m/%d/%H}.mp3",
                    "Station cue hour differs from the scheduled hour")
            schedule = block.get("scheduleSource") or document.get("scheduleSource")
            require(schedule == source_url(day), "Invalid station cue schedule")
            slot = block["slotId"]
            show = block.get("show") or document.get("show")
            require(type(slot) is int and slot > 0 and isinstance(show, str) and show.strip(), "Invalid station cue airing")
            segments = station_segments(appearances, block.get("jointInterviews", []) if direct else [])
            if segments:
                meta = dict(slotId=slot, show=show, start=start, schedule=schedule, audio=audio)
                entry = hours.setdefault(slot, dict(**meta, segments=[]))
                require(all(entry[k] == v for k, v in meta.items()), "Conflicting station cue sources")
                entry["segments"].extend(s for s in segments if s not in entry["segments"])
    for hour in hours.values():
        hour["segments"].sort(key=lambda s: (s["intro"], s["exit"], s["kind"]))
    return sorted(hours.values(), key=lambda h: (timestamp(h["start"]), h["slotId"]), reverse=True)


def observed_excerpts(directory, first, last):
    """Publish listening windows for partial shows outside the matched recording catalog."""
    excerpts = {}
    for path in sorted(directory.glob("*.json")):
        bundle = json.loads(path.read_text())
        require(bundle["station"] == "ČRo Plus", "Unexpected excerpt station")
        require(isinstance(bundle["show"], str) and bundle["show"].strip(), "Missing excerpt show")
        for row in bundle["recordings"]:
            day = date.fromisoformat(row["date"])
            if not first <= day <= last:
                continue
            primary = [air for air in row["airchecks"] if air["kind"] in {"full_clip", "primary_part"}]
            require(len(primary) == 1, "Expected one primary excerpt aircheck")
            air = primary[0]
            stations = {}
            for part in [air] + [item for item in row["airchecks"] if item["kind"] == "additional_part"]:
                slot = part["slotId"]
                require(type(slot) is int and slot > 0 and slot not in stations
                        and datetime.fromtimestamp(timestamp(part["scheduledStart"]), PRAGUE).date() == day
                        and part["scheduleSource"] == source_url(day), "Invalid excerpt schedule")
                stations[slot] = part
            source = urlsplit(row["source"])
            require(source.scheme == "https" and source.netloc in RECORDING_HOSTS | {"www.irozhlas.cz"}
                    and row["source"] not in excerpts, "Duplicate or invalid excerpt source")
            require(type(row["archiveSeconds"]) is int and row["archiveSeconds"] > 0, "Invalid excerpt duration")
            segments = []
            for segment in row["segments"]:
                slot = segment.get("aircheckSlotId", air["slotId"])
                require(slot in stations, "Unknown excerpt segment aircheck")
                part = stations[slot]
                matches = part["audioMatch"]["intervals"]
                intervals = sorted((i["referenceStart"], i["referenceEnd"]) for i in matches)
                require(all(type(a) is int and type(b) is int and 0 <= a < b <= row["archiveSeconds"]
                            for a, b in intervals), "Invalid reference interval")
                kind = segment["kind"]
                require(kind in {"interview", "joint_interview", "sequential_interview", "correspondent_report"},
                        "Unknown excerpt segment kind")
                intro, exit_cue = segment["introCue"], segment["exitCue"]
                check_cue_pair(intro, exit_cue)
                seconds = confirmed_seconds(intervals, intro[1], exit_cue[0])
                require(exit_cue[1] <= row["archiveSeconds"] and seconds > 0
                        and type(segment["matchedCoreSeconds"]) is int and seconds == segment["matchedCoreSeconds"], "Invalid verified excerpt duration")
                require(not segments or segments[-1]["exit"][0] <= intro[1], "Overlapping excerpt cores")
                windows = excerpt_aircheck_windows(matches, intro[1], exit_cue[0])
                segments.append(dict(kind=kind, intro=intro, exit=exit_cue, coreSeconds=seconds,
                                     aircheckWindows=windows))
                if part is not air:
                    segments[-1]["aircheck"] = dict(**checked_audio(part), slotId=slot, start=part["scheduledStart"])
            require(segments, "Missing excerpt segments")
            excerpts[row["source"]] = dict(show=bundle["show"], date=row["date"], source=row["source"],
                                           slotId=air["slotId"], start=air["scheduledStart"], schedule=air["scheduleSource"],
                                           audio=checked_audio(row["recording"]), aircheck=checked_audio(air),
                                           segments=segments)
    return sorted(excerpts.values(), key=lambda r: (r["start"], r["source"]), reverse=True)
