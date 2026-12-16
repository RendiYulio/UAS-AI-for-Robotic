"""Unit tests for colour detection on synthetic images."""

import os
import sys
import unittest

os.environ.setdefault("OPENBLAS_CORETYPE", "ARMV8")

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.detection.detector import TargetDetector
from src.utils.config import load_target_config


class DetectorTest(unittest.TestCase):
    def setUp(self):
        self.detector = TargetDetector(load_target_config())

    def _image_with(self, bgr, rect=(100, 100, 200, 200)):
        img = np.zeros((480, 640, 3), dtype=np.uint8)
        x, y, w, h = rect
        img[y:y + h, x:x + w] = bgr
        return img

    def test_detects_blue(self):
        img = self._image_with((255, 0, 0))
        detections = self.detector.detect(img)
        keys = [d["key"] for d in detections]
        self.assertIn("1", keys)

    def test_detects_yellow(self):
        img = self._image_with((0, 255, 255))
        keys = [d["key"] for d in self.detector.detect(img)]
        self.assertIn("2", keys)

    def test_detects_pink(self):
        # Light pink: high R and B, moderate G.
        img = self._image_with((203, 160, 255))
        keys = [d["key"] for d in self.detector.detect(img)]
        self.assertIn("3", keys)

    def test_empty_image(self):
        img = np.zeros((480, 640, 3), dtype=np.uint8)
        self.assertEqual(self.detector.detect(img), [])


if __name__ == "__main__":
    unittest.main()
