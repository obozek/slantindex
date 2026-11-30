import unittest

from scripts.check_commentary_repeats import confirmed, union


class RepeatEvidenceTests(unittest.TestCase):
    def test_adjacent_probes_tolerate_rounding_and_require_sustained_matches(self):
        def interval(a, b, offset, count):
            return dict(referenceStart=a, referenceEnd=b, aircheckStart=a + offset, aircheckEnd=b + offset,
                        probes=count, offsetSeconds=offset, minSimilarity=0.8)

        scan = dict(windowSeconds=8, threshold=0.55, probes=9, matchedProbes=8, intervals=[
            interval(0, 16, 700, 2), interval(16, 24, 700.1, 1), interval(24, 32, 699, 1),
            interval(40, 56, 500, 2), interval(56, 64, 500.2, 1), interval(60, 68, 500.2, 1)])
        self.assertEqual(confirmed(scan), [[0, 240], [400, 680]])
        self.assertEqual(union([(12, 51), (21, 40), (47, 52), (53, 54)]), [[12, 52], [53, 54]])
        scan["matchedProbes"] = 7
        with self.assertRaisesRegex(ValueError, "probe count"):
            confirmed(scan)
