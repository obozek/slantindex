import json
import tempfile
import unittest
from contextlib import closing
from datetime import date
from pathlib import Path

from slantindex.archive import connect
from slantindex.broadcasts import clip_credits, interview_cues, observed_excerpts, observed_station_cues
from slantindex.release import ROOT, build


class ResearchBundleTests(unittest.TestCase):
    def test_station_hour_keeps_shared_interview_and_skips_archive_clock(self):
        day = date(2026, 11, 8)
        audio = dict(url="https://croaod.cz/download/audiolog/plus/2026/11/08/15.mp3", sha256="a" * 64)
        block = dict(show="Odpolední Plus", slotId=120, scheduledStart="2026-11-08T15:07:00+01:00",
                     aircheck=audio, appearanceTimebase="station_hour", appearances=[
                         dict(name="host A", appearance="interview", introCue=[430, 432], exitCue=[500, 503]),
                         dict(name="host B", appearance="interview", introCue=[434, 439], exitCue=[500, 503])],
                     jointInterviews=[dict(participants=["host A", "host B"], introCue=[430, 440], exitCue=[500, 503])])
        bundle = dict(scheduleSource="https://api.rozhlas.cz/data/v2/schedule/day/2026/11/08/plus.json",
                      blocks=[block])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "hours.json"
            def read():
                path.write_text(json.dumps(bundle))
                return observed_station_cues(path.parent, day, day)
            hour, = read()
            self.assertEqual(hour["segments"], [dict(kind="joint_interview", intro=[430, 440], exit=[500, 503])])
            self.assertNotIn("host A", json.dumps(hour))
            del block["appearanceTimebase"]
            self.assertEqual(read(), [])
            block["hourAppearances"] = [dict(appearance="station_reporter", introCue=[600, 603], exitCue=[660, 665])]
            self.assertEqual(read()[0]["segments"][0]["kind"], "station_reporter")
            block["scheduledStart"] = "2026-11-08T16:07:00+01:00"
            with self.assertRaisesRegex(ValueError, "scheduled hour"):
                read()

    def test_shared_interview_counts_verified_core_once_and_keeps_distinct_roles(self):
        audio = {"url": "https://croaod.cz/episode.mp3", "sha256": "a" * 64}
        guest = dict(appearance="interview", editorialRole="external_guest", introCue=[10, 15], exitCue=[58, 67])
        block = dict(recording=audio, aircheck=dict(audio, url="https://croaod.cz/hour.mp3"), creditSource="credit", appearances=[
            guest, guest, dict(guest, editorialRole="station_analyst"), dict(guest, appearance="report")],
            audioMatch=dict(intervals=[dict(referenceStart=a, referenceEnd=b) for a, b in [(8, 24), (20, 28), (40, 64)]]))
        window, = interview_cues(block, "credit")["windows"]
        self.assertEqual(window["roles"], ["external_guest", "station_analyst"])
        self.assertEqual(window["verifiedCoreSeconds"], 31)
        guest["recordedInsertWindows"] = [[24, 43]]
        window, = interview_cues(block, "credit")["windows"]
        self.assertEqual(window["recordedInsertWindows"], [[24, 43]])
        self.assertEqual(window["verifiedCoreSeconds"], 24)
        del block["audioMatch"]
        self.assertNotIn("verifiedCoreSeconds", interview_cues(block, "credit")["windows"][0])

    def test_interview_continuation_uses_its_own_timestamps_and_recording(self):
        main = {"url": "https://croaod.cz/edition.mp3", "sha256": "a" * 64}
        hour = {"url": "https://croaod.cz/hour.mp3", "sha256": "b" * 64}
        first = dict(appearance="interview", introCue=[50, 56], exitCue=[99, 103])
        later = dict(appearance="interview", introCue=[601, 610], exitCue=[720, 729])
        part = dict(recording=hour, creditSource="episode", slotId=12, appearances=[later])
        block = dict(recording=main, creditSource="episode", slotId=12, appearances=[first], continuations=[part])
        cues = interview_cues(block, "episode")
        self.assertEqual(cues["audio"], main["url"])
        self.assertNotIn("recording", cues["windows"][0])
        self.assertEqual(cues["windows"][1], dict(intro=[601, 610], exit=[720, 729], recording=hour))
        part["slotId"] = 13
        with self.assertRaisesRegex(ValueError, "continuation airing"):
            interview_cues(block, "episode")

    def test_clip_credit_uses_the_edition_and_preserves_distinct_readers(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "credits.json"
            audio = {"url": "https://croaod.cz/test.mp3", "sha256": "a" * 64}
            clip = {"source": "clip", "author": "Private author",
                    "intervals": [{"edition": [113.4, 115]}, {"edition": [100, 114]}, {"edition": [117, 120]}],
                    "onAirCredit": {
                "speaker": "Private reader", "speakerCues": [[3, 8], [81, 87]], "capacityCue": [3, 8]}}
            edition = {"date": "2026-11-05", "source": "edition", "audio": audio, "clips": [clip]}
            path.write_text(json.dumps({"show": "Fixture", "editions": [edition]}))
            record = dict(edition, show="Fixture", clipCreditFile=path.name)
            public_audio, cues = clip_credits(record, path.parent, {})
            self.assertEqual(public_audio, audio)
            self.assertEqual([c["kind"] for c in cues["clip"]["creditCues"]], ["capacity", "reader", "reader"])
            self.assertEqual(cues["clip"]["editionWindows"], [[100, 115], [117, 120]])
            self.assertNotIn("Private", json.dumps(cues))
            self.assertNotIn("authorRole", cues["clip"])
            role = {"role": "external_commentator", "source": "https://example.org/editorial-role"}
            path.write_text(json.dumps({"show": "Fixture", "editions": [edition],
                                        "authorRoles": {clip["author"]: role}}))
            _, sourced = clip_credits(record, path.parent, {})
            self.assertEqual(sourced["clip"]["authorRole"], role)
            self.assertEqual(sourced["clip"]["creditCues"], cues["clip"]["creditCues"])
            self.assertNotIn("Private", json.dumps(sourced))
            clip["topic"] = "Recorded"
            clip["announcementConflict"] = dict(announcedTopic="Announced", recordedTopic="Recorded",
                                                introCue=[90, 100], contentCue=[102, 112], outroCue=[125, 130],
                                                privateNote="Private")
            path.write_text(json.dumps({"show": "Fixture", "editions": [edition]}))
            _, sourced = clip_credits(record, path.parent, {})
            self.assertEqual(sourced["clip"]["announcementConflict"], dict(announcedTopic="Announced", intro=[90, 100],
                                                                           exit=[125, 130], content=[102, 112]))
            clip["announcementConflict"]["contentCue"] = [121, 124]
            path.write_text(json.dumps({"show": "Fixture", "editions": [edition]}))
            with self.assertRaisesRegex(ValueError, "No matched audio"):
                clip_credits(record, path.parent, {})
            record["date"] = "2026-11-06"
            with self.assertRaisesRegex(ValueError, "Mismatched clip edition"):
                clip_credits(record, path.parent, {})

    def test_partial_recordings_stay_separate_and_private_fields_are_excluded(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            day = date(2026, 11, 5)
            clip = {"url": "https://www.irozhlas.cz/sites/default/files/audios/" + "1" * 32 + ".mp3", "sha256": "a" * 64}
            air = {"kind": "full_clip", "audioMatch": {"intervals": [
                {"referenceStart": 3, "referenceEnd": 40, "aircheckStart": 501.2, "aircheckEnd": 538.2},
                {"referenceStart": 39, "referenceEnd": 70, "aircheckStart": 799.3, "aircheckEnd": 830.3}]}, "slotId": 47, "scheduledStart": "2026-11-05T08:10:00+01:00",
                   "url": "https://croaod.cz/hour.mp3", "sha256": "b" * 64,
                   "scheduleSource": "https://api.rozhlas.cz/data/v2/schedule/day/2026/11/05/plus.json"}
            segment = {"kind": "joint_interview", "introCue": [1, 6], "exitCue": [60, 67],
                       "participants": ["Private fixture", "Another guest"], "matchedCoreSeconds": 54}
            row = {"source": "https://www.irozhlas.cz/fixture", "date": str(day), "archiveSeconds": 71,
                   "recording": clip, "airchecks": [air, {"kind": "excerpt_match"}], "segments": [segment]}
            path = directory / "early.json"
            bundle = {"station": "ČRo Plus", "show": "Fixture show", "recordings": [row]}
            path.write_text(json.dumps(bundle))
            result, = observed_excerpts(directory, day, day)
            self.assertEqual(result["segments"], [dict(kind="joint_interview", intro=[1, 6], exit=[60, 67], coreSeconds=54,
                                                       aircheckWindows=[[504.2, 538.2], [799.3, 820.3]])])
            self.assertEqual(result["aircheck"]["sha256"], "b" * 64)
            self.assertNotIn("Private fixture", json.dumps(result))
            self.assertFalse(observed_excerpts(directory, date(2026, 11, 6), date(2026, 11, 7)))
            second = dict(air, kind="additional_part", slotId=48, scheduledStart="2026-11-05T09:10:00+01:00",
                          url="https://croaod.cz/next-hour.mp3", sha256="c" * 64)
            row["airchecks"].append(second)
            segment["aircheckSlotId"] = 48
            path.write_text(json.dumps(bundle))
            result, = observed_excerpts(directory, day, day)
            self.assertEqual(result["segments"][0]["aircheck"]["slotId"], 48)
            self.assertEqual(result["segments"][0]["aircheck"]["sha256"], "c" * 64)
            segment["aircheckSlotId"] = 49
            path.write_text(json.dumps(bundle))
            with self.assertRaisesRegex(ValueError, "Unknown excerpt segment aircheck"):
                observed_excerpts(directory, day, day)
            segment["aircheckSlotId"] = 48
            second["scheduledStart"] = "2026-11-05T09:10:00"
            path.write_text(json.dumps(bundle))
            with self.assertRaisesRegex(ValueError, "UTC offset"):
                observed_excerpts(directory, day, day)
            second["scheduledStart"] += "+01:00"
            del segment["aircheckSlotId"]
            segment["matchedCoreSeconds"] += 1
            path.write_text(json.dumps(bundle))
            with self.assertRaisesRegex(ValueError, "verified excerpt duration"):
                observed_excerpts(directory, day, day)

    def test_external_research_bundle_is_used_as_a_unit(self):
        with tempfile.TemporaryDirectory() as folder, closing(connect(":memory:")) as db:
            bundle = Path(folder)
            for filename in ("institutions.json", "organization-proposals.json"):
                (bundle / filename).write_text("[]")
            (bundle / "broadcasts").mkdir()
            entry = {"source": "https://plus.rozhlas.cz/test-recording", "date": "2026-11-05",
                     "show": "Test", "topic": "Fixture", "organizations": [],
                     "creditSource": "https://plus.rozhlas.cz/test-credits",
                     "guestCredits": [{"name": "Fixture guest", "capacity": "Fixture capacity"}],
                     "clips": [{"topic": "Excerpt", "source": "https://plus.rozhlas.cz/test-clip",
                                "archiveSeconds": 77, "internalNote": "private fixture"}],
                     "slots": [{"id": 1, "interviewCueFile": "evidence.json", "start": "2026-11-05T12:00:00+01:00",
                                "end": "2026-11-05T12:15:00+01:00", "repeat": False}]}
            (bundle / "broadcasts/checked.json").write_text(json.dumps([entry]))
            (bundle / "airtime").mkdir()
            audio = {"url": "https://croaod.cz/download/test.mp3", "sha256": "a" * 64}
            block = {"slotId": 1, "creditSource": entry["creditSource"], "recording": audio, "appearances": [
                {"appearance": "interview", "name": "Private fixture", "introCue": [10, 18], "exitCue": [71, 77]},
                {"appearance": "interview", "introCue": [10, 18], "exitCue": [71, 77]},
                {"appearance": "interview", "introCue": [90, 96]}]}
            cue_path = bundle / "airtime/evidence.json"
            cue_path.write_text(json.dumps({"blocks": [block]}))
            release = build(db, date(2026, 11, 27), "observed", ROOT / "data/archive", research_dir=bundle)
            self.assertEqual([ep["source"] for ep in release["broadcasts"]], [entry["source"]])
            self.assertEqual(release["broadcasts"][0]["clips"], [
                {"topic": "Excerpt", "source": "https://plus.rozhlas.cz/test-clip", "archiveSeconds": 77}])
            self.assertEqual(release["broadcasts"][0]["listedGuestCount"], 1)
            self.assertNotIn("Fixture guest", json.dumps(release["broadcasts"]))
            self.assertNotIn("Fixture capacity", json.dumps(release["broadcasts"]))
            self.assertNotIn("Private fixture", json.dumps(release["broadcasts"]))
            self.assertEqual(release["broadcasts"][0]["slots"][0]["interviewCues"], {
                "audio": audio["url"], "sha256": audio["sha256"], "windows": [{"intro": [10, 18], "exit": [71, 77]}]})
            self.assertEqual(release["institutions"], [])
            self.assertEqual(release["positionSources"], [])
            self.assertEqual(release["airtime"], [])
            self.assertIsNone(release["researchWindow"])

            block["appearances"][0]["exitCue"] = [9, 12]
            cue_path.write_text(json.dumps({"blocks": [block]}))
            with self.assertRaisesRegex(ValueError, "before its introduction"):
                build(db, date(2026, 11, 27), "observed", ROOT / "data/archive", research_dir=bundle)
