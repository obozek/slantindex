from copy import deepcopy
from datetime import date
import json
import sqlite3
import unittest
from unittest.mock import patch

from scripts.export_public_sqlite import populate
from scripts.verify_release import verify
from slantindex.reviewed_contributions import current_assessments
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

    def test_former_assessment_is_resolvable_in_both_public_formats(self):
        data = edition("observed", end=date(2026, 12, 6))
        bundle = data["textReviews"]
        historical_id = "tomio-okamura-cultural-2026-12"
        self.assertNotIn(historical_id, bundle["assessments"])
        historical = bundle["historicalAssessments"][historical_id]
        self.assertEqual((historical["subject"], historical["axis"], historical["status"]),
                         ("tomio-okamura", "cultural", "insufficient"))
        self.assertTrue(historical["evidence"]["url"].endswith("9660854"))

        with sqlite3.connect(":memory:") as db:
            populate(db, data)
            result = db.execute("""
                SELECT a.assessment, h.document FROM reviewed_appearance a
                JOIN historical_assessment h
                  ON h.id = json_extract(a.document, '$.corrections[0].fromAssessment')
                WHERE a.person = ? AND a.axis = ?
            """, ("Tomio Okamura", "cultural")).fetchone()
            self.assertIsNone(result[0])
            self.assertEqual(json.loads(result[1]), historical)

        missing = deepcopy(data)
        missing["textReviews"]["historicalAssessments"].clear()
        with self.assertRaisesRegex(ValueError, "Missing historical text assessment"):
            verify(missing)
        duplicate = deepcopy(data)
        duplicate["textReviews"]["assessments"][historical_id] = historical
        with self.assertRaisesRegex(ValueError, "duplicated in correction history"):
            verify(duplicate)

    def test_removed_assessment_is_not_restored_from_its_history_reference(self):
        historical_id = "tomio-okamura-cultural-2026-12"

        def remaining_assessments(records):
            reviews = current_assessments(records)
            reviews.pop(historical_id)
            return reviews

        with patch("slantindex.reviewed_contributions.current_assessments", side_effect=remaining_assessments):
            data = edition("observed", end=date(2026, 12, 6))
        bundle = data["textReviews"]
        cultural = next(row for row in bundle["decisions"] if row["person"] == "Tomio Okamura"
                        and row["date"] == "2026-12-03" and row["axis"] == "cultural")
        self.assertIsNone(cultural["corrections"][0]["fromAssessment"])
        self.assertNotIn(historical_id, bundle["historicalAssessments"])
        self.assertEqual(verify(data)["axes"], {"economic": None, "cultural": None})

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
