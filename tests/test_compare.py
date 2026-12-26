import unittest
from unittest.mock import Mock
import numpy as np
import cv2
from research.compare import inspect, summarize


class CameraTests(unittest.TestCase):
    def test_dark_and_ambiguous(self):
        net = Mock()
        net.detect.side_effect = [(0, None), (1, [[0]]), (2, [[0], [0]])]
        row = inspect(
            np.zeros((360, 640, 3), np.uint8),
            net,
            np.arange(256, dtype=np.uint8),
            cv2.createCLAHE(2.0, (8, 8)),
            60,
        )
        self.assertEqual(
            summarize([row]),
            dict(frames=1, median=0, contrast=0, gate=0, raw=0, gamma=1, clahe=0),
        )

    def test_wrong_resolution(self):
        with self.assertRaises(ValueError):
            inspect(np.zeros((480, 640, 3)), None, None, None, 60)

    def test_empty(self):
        with self.assertRaises(ValueError):
            summarize([])
