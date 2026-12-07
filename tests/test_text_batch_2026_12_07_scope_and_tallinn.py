from datetime import date
import unittest

from scripts.verify_release import verify
from test_public_verification import edition


class ScopeAndTallinnReviewTest(unittest.TestCase):
    def test_preview_question_does_not_assign_a_cultural_score(self):
        data = edition("observed", end=date(2026, 12, 6))
        decisions = {row["axis"]: row for row in data["textReviews"]["decisions"]
                     if row["person"] == "Tomio Okamura" and row["date"] == "2026-12-03"}
        self.assertEqual(decisions["economic"]["assessment"], "spd-economic-2025")
        cultural = decisions["cultural"]
        self.assertEqual(cultural["status"], "awaiting")
        self.assertIsNone(cultural["assessment"])
        self.assertEqual(cultural["slots"], [])
        correction, = cultural["corrections"]
        self.assertEqual((correction["fromStatus"], correction["toStatus"]), ("relevant", "awaiting"))
        self.assertEqual(correction["fromAssessment"], "tomio-okamura-cultural-2026-12")
        self.assertEqual(correction["source"], cultural["scopeSource"])

    def test_border_contribution_has_institutional_review_without_a_score_or_weight(self):
        data = edition("observed", end=date(2026, 12, 6))
        bundle = data["textReviews"]
        economic, cultural = [row for row in bundle["decisions"] if row["person"] == "Zdeněk Beránek"]
        self.assertEqual((economic["axis"], economic["status"]), ("economic", "excluded"))
        self.assertEqual((cultural["axis"], cultural["status"], cultural["slots"]), ("cultural", "relevant", []))
        review = bundle["assessments"][cultural["assessment"]]
        self.assertEqual(review["subject"], "velvyslanectvi-cr-v-tallinnu")
        self.assertEqual(review["status"], "insufficient")
        self.assertIsNone(review["score"])
        correction, = cultural["corrections"]
        self.assertIsNone(correction["fromAssessment"])
        self.assertEqual(correction["toAssessment"], review["id"])
        self.assertEqual(correction["source"], review["evidence"]["url"])
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})
