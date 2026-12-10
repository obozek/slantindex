import hashlib
import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/research/text-batches/2026-12-10-page-not-found-profile-axes.json"
GUEST_PAGE = ROOT / "site/src/pages/hoste/[id].astro"


class PageNotFoundProfileAxesBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = json.loads(BATCH.read_text())
        cls.profile = cls.batch["institutions"][0]
        cls.assessments = {row["id"]: row for row in cls.batch["assessments"]}

    def test_institution_profile_has_current_ownership_and_both_axes(self):
        self.assertEqual(self.profile["id"], "page-not-found")
        self.assertIn("rovným dílem vlastní", self.profile["description"])
        self.assertEqual({note["axis"] for note in self.profile["axisNotes"]}, {"economic", "cultural"})
        self.assertIn("nepřenášejí", self.profile["finding"])

    def test_both_institutional_reviews_are_approved_without_invented_scores(self):
        self.assertEqual({row["axis"] for row in self.assessments.values()}, {"economic", "cultural"})
        for assessment in self.assessments.values():
            self.assertEqual(assessment["subject"], "page-not-found")
            self.assertEqual(assessment["organization"], "Page Not Found")
            self.assertEqual((assessment["status"], assessment["score"]), ("insufficient", None))
            self.assertEqual((assessment["decision"], assessment["publishable"]), ("approved", True))
            self.assertIn("ani 0", assessment["reason"])

    def test_evidence_hashes_are_reproducible(self):
        for assessment in self.assessments.values():
            digest = hashlib.sha256(json.dumps(
                assessment["evidence"], ensure_ascii=False, sort_keys=True,
                separators=(",", ":"),
            ).encode()).hexdigest()
            self.assertEqual(assessment["evidenceHash"], digest)

    def test_logo_is_public_and_attributed_under_cc_by(self):
        logo = self.batch["images"]["page-not-found"]
        self.assertEqual(logo["license"], "CC BY 4.0")
        self.assertEqual(logo["credit"], "Firma na nápady s.r.o.")
        self.assertTrue(logo["source"].startswith("https://commons.wikimedia.org/wiki/File:"))
        self.assertTrue((ROOT / "site/public" / logo["image"].lstrip("/")).is_file())

    def test_affiliations_at_the_appearance_remain_person_specific(self):
        affiliations = {row["guest"]: row for row in self.batch["affiliations"]}
        self.assertEqual(set(affiliations), {"adela-karolyova", "apolena-rychlikova"})
        self.assertTrue(all(row["institution"] == "page-not-found" for row in affiliations.values()))
        self.assertIn("spoluautorka", affiliations["adela-karolyova"]["role"].lower())
        self.assertIn("spolumajitelka", affiliations["apolena-rychlikova"]["role"].lower())

    def test_full_transcript_resolves_four_previous_awaiting_reviews_as_excluded(self):
        decisions = self.batch["reviewedAppearances"]
        self.assertEqual(len(decisions), 4)
        self.assertEqual({row["axis"] for row in decisions}, {"economic", "cultural"})
        self.assertEqual({row["subject"] for row in decisions}, {"adela-karolyova", "apolena-rychlikova"})
        for row in decisions:
            self.assertEqual((row["status"], row["assessment"]), ("excluded", None))
            self.assertEqual((row["previousRevision"], row["revision"]), (1, 2))
            self.assertIn("úplný přepis", row["correctionReason"].lower())
            self.assertEqual(row["source"], row["correctionSource"])

    def test_no_unlicensed_adela_portrait_is_added(self):
        self.assertNotIn("adela-karolyova", self.batch["images"])
        patch = self.batch["guestProfilePatches"][0]
        self.assertEqual(patch["id"], "adela-karolyova")
        self.assertIn("nevystupovala jako mluvčí", patch["description"])

    def test_axis_summary_prefers_latest_review_over_stale_appearance_copy(self):
        source = GUEST_PAGE.read_text()
        self.assertIn("const axisDecision = appearanceDecisions", source)
        self.assertIn("const reason = axisDecision?.reason ?? a[axis]", source)
        self.assertIn("Doklad k vyřazení", source)


if __name__ == "__main__":
    unittest.main()
