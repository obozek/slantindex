import json
from datetime import date
from unittest import TestCase
from urllib.parse import urlsplit

from slantindex.release import ROOT


class InstitutionalBaselineTests(TestCase):
    def test_each_profile_has_a_unique_identity_and_traceable_sources(self):
        profiles = json.loads((ROOT / "data/research/institutions.json").read_text())
        self.assertGreater(len(profiles), 0)
        self.assertEqual(len(profiles), len({p["id"] for p in profiles}))
        for p in profiles:
            with self.subTest(profile=p["id"]):
                self.assertRegex(p["id"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
                for key in ("name", "kind", "description", "finding"):
                    self.assertTrue(p[key].strip())
                example = p["example"]
                date.fromisoformat(example["date"])
                self.assertTrue(example["show"] and example["topic"])
                for url in (p["about"], p["publication"], example["url"]):
                    self.assertEqual(urlsplit(url).scheme, "https")
                    self.assertTrue(urlsplit(url).hostname)
                self.assertEqual(urlsplit(example["url"]).hostname, "plus.rozhlas.cz")
