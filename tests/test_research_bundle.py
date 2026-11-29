import json
import tempfile
import unittest
from contextlib import closing
from datetime import date
from pathlib import Path

from slantindex.archive import connect
from slantindex.release import ROOT, build


class ResearchBundleTests(unittest.TestCase):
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
