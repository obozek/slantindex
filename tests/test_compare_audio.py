import unittest

from scripts.compare_audio import summarize


class AudioSummaryTests(unittest.TestCase):
    def test_merge_overlapping_final_probe_and_preserve_gaps_and_edits(self):
        rows = [(0, 30.1, 30.1, .94), (8, 38.1, 30.1, .9), (16, 46.1, 30.1, .2),
                (24, 54.1, 30.1, .88), (32, 80.7, 48.7, .93), (34, 82.7, 48.7, .74)]
        result = summarize(rows, .74)
        self.assertEqual((result["probes"], result["matchedProbes"]), (6, 5))
        self.assertEqual(result["intervals"], [
            dict(referenceStart=0, referenceEnd=16, aircheckStart=30.1, aircheckEnd=46.1,
                 offsetSeconds=30.1, probes=2, minSimilarity=.9),
            dict(referenceStart=24, referenceEnd=32, aircheckStart=54.1, aircheckEnd=62.1,
                 offsetSeconds=30.1, probes=1, minSimilarity=.88),
            dict(referenceStart=32, referenceEnd=42, aircheckStart=80.7, aircheckEnd=90.7,
                 offsetSeconds=48.7, probes=2, minSimilarity=.74)])
        self.assertEqual(summarize(rows, .99)["intervals"], [])
