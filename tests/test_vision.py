import hashlib
import unittest
from pathlib import Path
from unittest.mock import Mock

import cv2
import numpy as np

from iris.tracking import detect, smooth, MODEL
from iris.demo import draw


class VisionTests(unittest.TestCase):
    frame = np.zeros((192, 320, 3), dtype=np.uint8)

    def test_pretrained_model(self):
        expected = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
        self.assertEqual(hashlib.sha256(Path(MODEL).read_bytes()).hexdigest(), expected)
        net = cv2.FaceDetectorYN.create(MODEL, "", (320, 192), 0.65, 0.3, 100)
        self.assertIsNone(detect(net, self.frame, None, None))

    def test_smoothing_rejects_jitter(self):
        origin = (0.5, 0.5)
        self.assertEqual(smooth(origin, (0.501, 0.5)), origin)
        self.assertTrue(0.5 < smooth(origin, (0.8, 0.5))[0] < 0.8)

    def test_target_continuity(self):
        detector = Mock()
        detector.detect.return_value = (
            1,
            np.array(
                [
                    [30, 60, 60, 60, 45, 85, 75, 85, 60, 94],
                    [200, 50, 90, 90, 220, 85, 270, 85, 245, 96],
                ]
            ),
        )
        self.assertGreater(detect(detector, self.frame, None, None)[0], 0.5)
        self.assertLess(detect(detector, self.frame, (0.18, 0.48), None)[0], 0.5)

    def test_demo_moves(self):
        self.assertFalse(np.array_equal(draw((-0.5, 0)), draw((0.5, 0))))
