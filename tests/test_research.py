import unittest
from collections import Counter
import numpy as np
from research.baseline import aggregate
from research.trial import outcome, quality, region
from research.signal import stretch


class EvaluationTests(unittest.TestCase):
    def test_journal_deduplication_by_source(self):
        stats = aggregate(
            [
                "pam_howdy(sddm:auth): Login approved",
                "sddm: Login approved",
                "pam_howdy(eye-lock-face:auth): Failure, image too dark",
                "pam_howdy(other:auth): Login approved",
            ]
        )
        self.assertEqual(stats["sddm"], {"approved": 1})
        self.assertEqual(stats["eye-lock-face"], {"dark": 1})

    def test_histogram(self):
        self.assertEqual(quality(np.array([31, 31, 31, 32, 32]), 60), "usable")
        self.assertEqual(quality(np.array([31, 31, 31, 31, 32]), 60), "dark")
        self.assertEqual(quality(np.array([30]), 60), "black")

    def test_stage(self):
        counts = Counter()
        for key, expected in [
            ("read", "capture_error"),
            ("black", "black"),
            ("dark", "dark"),
            ("usable", "no_single_face"),
            ("encoded", "no_match"),
            ("matched", "matched"),
        ]:
            counts[key] += 1
            self.assertEqual(outcome(counts), expected)

    def test_invalid_box(self):
        self.assertIsNone(region([0, 0, float("nan"), 60], 569, 320))
        self.assertIsNone(region([0, 0, 12, 12], 569, 320))
        self.assertEqual(region([120, 50, 80, 80], 320, 192), (120, 57, 200, 137))

    def test_signal(self):
        self.assertIsNone(stretch(np.ones((64, 64), dtype=np.uint8)))
        out = stretch(np.tile(np.arange(64, dtype=np.uint8), (64, 1)))
        self.assertEqual((out.min(), out.max()), (0, 255))
