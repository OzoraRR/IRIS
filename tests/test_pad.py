import unittest
import numpy as np
from research.pad.dataset import parse
from research.pad.features import features, UNIFORM
from research.pad.model import fit, weights
from research.pad.train import clips, metrics, choose
from research.pad.pilot import decision


class PadTests(unittest.TestCase):
    def test_groups(self):
        for person, split in [(1, "train"), (4, "validation")]:
            row = parse(f"./train_img/train_img/color/{person}_HR_4.avi_25_fake.jpg")
            self.assertEqual(row[0], split)
            self.assertEqual(row[-1], "video")
        with self.assertRaises(ValueError):
            parse("./test_img/test_img/color/1_7.avi_25_real.jpg")

    def test_texture(self):
        self.assertEqual(len(set(UNIFORM)), 59)
        vec = features(np.full((128, 128, 3), 128, np.uint8))
        self.assertEqual(vec.shape, (543,))
        self.assertTrue(np.isfinite(vec).all())

    def test_weights_and_training(self):
        meta = np.array(
            [["train", "a", "1", "live"]] * 3 + [["train", "b", "2", "video"]]
        )
        w = weights(meta)
        self.assertAlmostEqual(w[:3].sum(), w[3])
        x = np.array([[1, 1]] * 3 + [[-1, -1]], dtype=np.float32)
        a, _ = fit(x, meta, x, meta, 5, epochs=3)
        b, _ = fit(x, meta, x, meta, 5, epochs=3)
        for left, right in zip(a, b):
            np.testing.assert_allclose(left, right)
        labels, scores = clips(meta, [0.9, 0.99, 0.8, 0.1])
        self.assertEqual(len(labels), 2)
        self.assertEqual(metrics(labels, scores, choose(labels, scores))["acer"], 0)

    def test_error_rates(self):
        m = metrics(
            np.array(["live", "video", "warped", "cut"]),
            np.array([0.4, 0.2, 0.1, 0.9]),
            0.5,
        )
        self.assertEqual(m["bpcer"], 1.0)
        self.assertAlmostEqual(m["apcer"], 1 / 3)

    def test_abstain(self):
        self.assertEqual(decision([1] * 6, 0.5), "unscored")
        self.assertEqual(decision([1] * 3 + [0] * 4, 0.5), "attack")
