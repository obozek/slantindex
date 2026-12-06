import json
from datetime import date
from unittest import TestCase
from urllib.parse import urlsplit

from slantindex.release import ROOT
from slantindex.text_batches import text_batches


class InstitutionalBaselineTests(TestCase):
    def test_each_profile_has_a_unique_identity_and_traceable_sources(self):
        directory = ROOT / "data/research"
        profiles = json.loads((directory / "institutions.json").read_text())
        workplace_examples = {
            (a["institution"], a["url"], a["date"], a["show"])
            for batch in text_batches(directory)
            for profile in batch.get("guestProfiles", []) + batch.get("guestProfilePatches", [])
            for a in profile.get("appearances", [])
            if a.get("institution") and a.get("workplace") and a.get("professionalSource", {}).get("url")
        }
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
                hostname = urlsplit(example["url"]).hostname
                self.assertIn(hostname, {"plus.rozhlas.cz", "radiozurnal.rozhlas.cz", "www.mujrozhlas.cz"})
                if hostname == "www.mujrozhlas.cz":
                    episodes = json.loads((ROOT / "data/research/broadcasts" / (example["date"] + ".json")).read_text())
                    self.assertTrue(any(ep["source"] == example["url"] and ep["show"] == example["show"]
                                        for ep in episodes))
                    guests = json.loads((ROOT / "data/research/public-guest-profiles.json").read_text())
                    self.assertTrue(any(a.get("institution") == p["id"] and
                                        (a["url"] == example["url"] or a.get("archiveUrl") == example["url"])
                                        and a["date"] == example["date"] and a["show"] == example["show"]
                                        for guest in guests for a in guest["appearances"]))
                if hostname == "radiozurnal.rozhlas.cz":
                    records = (ep for path in (directory / "broadcasts").glob("*.json")
                               for ep in json.loads(path.read_text()))
                    workplace_key = (p["id"], example["url"], example["date"], example["show"])
                    self.assertTrue(any(ep.get("creditSource") == example["url"] and ep["date"] == example["date"]
                                        and ep["show"] == example["show"]
                                        and (p["name"] in ep["organizations"] or workplace_key in workplace_examples)
                                        for ep in records))

    def test_public_axis_notes_cite_a_dated_source_for_each_reason(self):
        profiles = json.loads((ROOT / "data/research/institutions.json").read_text())
        for profile in profiles:
            for note in profile.get("axisNotes", []):
                with self.subTest(institution=profile["id"], axis=note["axis"]):
                    self.assertIn(note["axis"], {"economic", "cultural"})
                    date.fromisoformat(note["date"])
                    self.assertTrue(note["reason"].strip() and note["document"].strip())
                    self.assertEqual(urlsplit(note["url"]).scheme, "https")
                    self.assertTrue(urlsplit(note["url"]).hostname)
