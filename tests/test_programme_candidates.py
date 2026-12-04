import json
import unittest
from datetime import date

from slantindex.programme_candidates import candidates, programme_rows


class ProgrammeCandidatesTests(unittest.TestCase):
    def test_guest_description_is_distinct_from_structured_presenter(self):
        body = {"data": [{
            "id": 12, "title": "Rozhovory", "station": "plus", "repetition": False,
            "since": "2026-11-24T10:00:00+01:00", "till": "2026-11-24T10:30:00+01:00",
            "edition": {"id": 200}, "persons": [{"name": "Moderátor"}],
            "description": "Hostem je Jana Nováková. Moderuje Karel Novák.",
        }, {
            "id": 13, "title": "Rozhovory", "station": "plus", "repetition": True,
            "since": "2026-11-23T23:50:00+01:00", "till": "2026-11-24T00:15:00+01:00",
            "edition": {"id": 200}, "description": "Položka z předchozího dne.",
        }]}
        rows = list(programme_rows(json.dumps(body).encode(), date(2026, 11, 24)))
        self.assertEqual([row["id"] for row in rows], [12])
        report = candidates(rows, [])
        self.assertEqual(report["counts"]["unmatchedWithExplicitGuestCue"], 1)
        self.assertNotIn("Jana Nováková", json.dumps(report, ensure_ascii=False))
        self.assertNotIn("Moderátor", json.dumps(report, ensure_ascii=False))

    def test_repeat_requires_unique_prior_original_from_same_series(self):
        def slot(id_, start, repeat, series=200, text="Hostem je Jana Nováková."):
            return dict(id=id_, day="2026-11-24", start=start, repeat=repeat,
                        show="Rozhovory", series=series, text=text, source="https://example.test/day")

        known = [{"source": "https://example.test/episode", "slots": [{"id": 1}]}]
        rows = [
            slot(1, 2000, False),
            slot(2, 3000, True),
            slot(3, 3000, True, series=201),
            slot(4, 1000, True),
            slot(5, 4000, None),
            slot(6, 5000, True, text="Hostem je někdo jiný."),
            slot(7, 2000 + 8 * 86400, True),
        ]
        result = candidates(rows, known)
        self.assertEqual([r["id"] for r in result["unmatched"] if r["candidateEdition"]], [2])
        self.assertEqual(result["counts"]["matched"], 1)
        self.assertFalse(any(r["candidateEdition"] for r in
                             candidates(rows + [slot(8, 6000, False)], known)["unmatched"]))
