import unittest
import numpy as np
from research.verification import NAMES, SIZE, calibrate, eer, rates, scores, select
from research.owner_trial import evaluate_attempt


class VerificationTests(unittest.TestCase):
    def test_no_overlap(self):
        names = [f"person{i}/{j}.jpg" for i in range(SIZE * 2 + 8) for j in range(3)]
        train, test = select(names)
        self.assertEqual((train, test), select(names[::-1]))
        self.assertFalse(
            {a.split("/")[0] for a, b in train} & {a.split("/")[0] for a, b in test}
        )
        self.assertTrue(all(a != b for a, b in train + test))

    def test_ties(self):
        cut = calibrate([0.9, 0.8, 0.8, 0.7], 0.50)
        self.assertGreater(cut, 0.8)
        self.assertEqual(rates([0.9], [0.9, 0.8, 0.8, 0.7], cut)["fmr"], 0.25)

    def test_eer(self):
        self.assertEqual(eer([0.8, 0.9], [0.1, 0.2]), 0)
        self.assertAlmostEqual(eer([0.5], [0.5]), 0.5)
        self.assertEqual(eer([0.1], [0.9]), 1)

    def test_counts(self):
        genuine, neg = scores([([1, 0], [1, 0]), ([0, 1], [0, 1])])
        self.assertEqual(genuine.tolist(), [1, 1])
        self.assertEqual(neg.tolist(), [0, 0])
        stats = rates([0.49, 0.5], [0.1, 0.3, 0.5, 0.6], 0.5)
        self.assertEqual(stats["balanced_accuracy"], 0.5)

    def test_no_match_attempt(self):
        self.assertIsNone(evaluate_attempt({}, None, {}))
        sample = {n: (np.array([1.0, 0.0]), 1.0) for n in NAMES}
        self.assertTrue(
            all(evaluate_attempt(sample, sample, {n: 0.8 for n in NAMES}).values())
        )

    def test_invalid(self):
        for values in [[], [np.nan], [np.inf]]:
            with self.assertRaises(ValueError):
                calibrate(values)
