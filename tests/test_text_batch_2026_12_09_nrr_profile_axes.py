import hashlib
import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/research/text-batches/2026-12-09-nrr-profile-axes.json"
REVIEWS = ROOT / "data/research/reviewed-contributions.json"


class NrrProfileAxesBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(BATCH.read_text())
        cls.profile = cls.batch["institutions"][0]
        cls.assessment = cls.batch["assessments"][0]
        appearances = json.loads(REVIEWS.read_text())["appearances"]
        cls.appearance = next(row for row in appearances if
            row["recording"].endswith(
                "investicni-rozpocet-jedina-opravdova-investice-na-pristi-rok-jsou-dukovany-varuje-ekonom"
            ) and row["person"] == "Mojmír Hampl" and row["axis"] == "cultural")

    def test_profile_separates_owner_and_finishes_both_axes(self):
        self.assertEqual(self.profile["id"], "narodni-rozpoctova-rada")
        self.assertIn("nikoli automaticky", self.profile["finding"])
        self.assertIn("Nedostatek podkladů", self.profile["finding"])
        notes = {note["axis"]: note for note in self.profile["axisNotes"]}
        self.assertEqual(set(notes), {"economic", "cultural"})
        self.assertIn("nelze poctivě odvodit", notes["economic"]["reason"])
        self.assertIn("není osobním skóre člena rady", notes["cultural"]["reason"])

    def test_cultural_review_is_publishable_without_invented_zero(self):
        assessment = self.assessment
        self.assertEqual(
            (assessment["subject"], assessment["organization"], assessment["axis"]),
            ("narodni-rozpoctova-rada", "Národní rozpočtová rada", "cultural"),
        )
        self.assertEqual((assessment["status"], assessment["score"]),
                         ("insufficient", None))
        self.assertEqual((assessment["decision"], assessment["publishable"]),
                         ("approved", True))
        digest = hashlib.sha256(json.dumps(
            assessment["evidence"], ensure_ascii=False, sort_keys=True,
            separators=(",", ":"),
        ).encode()).hexdigest()
        self.assertEqual(assessment["evidenceHash"], digest)

    def test_fiscal_appearance_is_explicitly_out_of_cultural_denominator(self):
        appearance = self.appearance
        self.assertEqual((appearance["capacity"], appearance["organization"]),
                         ("institution", "Národní rozpočtová rada"))
        self.assertEqual((appearance["axis"], appearance["status"],
                          appearance["assessment"]),
                         ("cultural", "excluded", None))
        self.assertIn("vyjímá z kulturní osy", appearance["reason"])
        self.assertTrue(appearance["source"].startswith("https://plus.rozhlas.cz/"))

    def test_profile_has_local_official_media_logo(self):
        image = self.batch["images"]["narodni-rozpoctova-rada"]
        self.assertIn("oficiální sekci pro média", image["license"])
        self.assertEqual(image["credit"], "Národní rozpočtová rada")
        self.assertTrue(image["source"].startswith("https://www.rozpoctovarada.cz/"))
        self.assertTrue((ROOT / "site/public" / image["image"].lstrip("/")).is_file())


if __name__ == "__main__":
    unittest.main()
