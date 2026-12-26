import unittest
import numpy as np
from research.rgb import normalize, metrics, prepare, align, TARGET


class RGBTests(unittest.TestCase):
    def test_degenerate_descriptors(self):
        for value in [0, np.nan, np.inf]:
            with self.assertRaises(ValueError):
                normalize(np.full(128, value))

    def test_centroid(self):
        x = normalize(np.array([3.0, 4.0]))
        np.testing.assert_allclose(x, [0.6, 0.8])
        self.assertAlmostEqual(float(x @ x), 1.0)

    def test_channel_order(self):
        crop = np.zeros((112, 112, 3), np.uint8)
        crop[:, :, 0] = 255
        for model, expected in [("ArcFace", [-1, -1, 1]), ("AdaFace", [1, -1, -1])]:
            tensor = prepare(crop, model)
            self.assertEqual(tensor.shape, (1, 3, 112, 112))
            np.testing.assert_allclose(tensor[0, :, 0, 0], expected)

    def test_landmarks(self):
        img = np.arange(112 * 112 * 3, dtype=np.uint8).reshape(112, 112, 3)
        np.testing.assert_array_equal(align(img, TARGET), img)

    def test_summary(self):
        self.assertEqual(metrics([], []), {"samples": 0})
        result = metrics([0.5, 0.6, 0.7], [10.0, 15.0, 20.0])
        self.assertEqual(result["cosine_median"], 0.6)
        self.assertEqual(result["median_ms"], 15.0)
