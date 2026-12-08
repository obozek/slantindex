import json
from unittest import TestCase

from slantindex.release import ROOT


class ApaProfileCorrectionTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads((
            ROOT / "data/research/text-batches/2026-12-08-z-apa-profile-correction.json"
        ).read_text())

    def test_profile_has_both_axes_and_media_logo_rules(self):
        profile, = self.batch["institutions"]
        self.assertEqual(profile["id"], "asociace-producentu-v-audiovizi")
        self.assertEqual({note["axis"] for note in profile["axisNotes"]}, {"economic", "cultural"})
        self.assertIn("pro-media", profile["logoRules"])
        self.assertIn("1,6 miliardy", profile["finding"])

    def test_cultural_scope_is_a_traceable_correction(self):
        decision, = self.batch["reviewedAppearances"]
        self.assertEqual((decision["axis"], decision["status"]), ("cultural", "excluded"))
        self.assertEqual((decision["previousRevision"], decision["revision"]), (1, 2))
        self.assertEqual(decision["source"], decision["scopeSource"])
        self.assertIn("státní pobídky", decision["quote"])
