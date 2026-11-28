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
            entry = json.loads(next((ROOT / "data/research/broadcasts").glob("*.json")).read_text())[0]
            (bundle / "broadcasts/checked.json").write_text(json.dumps([entry]))
            release = build(db, date(2026, 11, 27), "observed", ROOT / "data/archive", research_dir=bundle)
            self.assertEqual([ep["source"] for ep in release["broadcasts"]], [entry["source"]])
            self.assertEqual(release["institutions"], [])
            self.assertEqual(release["positionSources"], [])
            self.assertEqual(release["airtime"], [])
            self.assertIsNone(release["researchWindow"])
