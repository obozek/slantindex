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
                     "guestCredits": [{"name": "Fixture guest", "capacity": "Fixture capacity"}],
                     "clips": [{"topic": "Excerpt", "source": "https://plus.rozhlas.cz/test-clip",
                                "archiveSeconds": 77, "internalNote": "private fixture"}],
                     "slots": [{"id": 1, "start": "2026-11-05T12:00:00+01:00",
                                "end": "2026-11-05T12:15:00+01:00", "repeat": False}]}
            (bundle / "broadcasts/checked.json").write_text(json.dumps([entry]))
            release = build(db, date(2026, 11, 27), "observed", ROOT / "data/archive", research_dir=bundle)
            self.assertEqual([ep["source"] for ep in release["broadcasts"]], [entry["source"]])
            self.assertEqual(release["broadcasts"][0]["clips"], [
                {"topic": "Excerpt", "source": "https://plus.rozhlas.cz/test-clip", "archiveSeconds": 77}])
            self.assertEqual(release["broadcasts"][0]["listedGuestCount"], 1)
            self.assertNotIn("Fixture guest", json.dumps(release["broadcasts"]))
            self.assertNotIn("Fixture capacity", json.dumps(release["broadcasts"]))
            self.assertEqual(release["institutions"], [])
            self.assertEqual(release["positionSources"], [])
            self.assertEqual(release["airtime"], [])
            self.assertIsNone(release["researchWindow"])
