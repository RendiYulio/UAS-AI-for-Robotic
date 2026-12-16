"""Unit tests for geometry transforms."""

import math
import os
import sys
import unittest

os.environ.setdefault("OPENBLAS_CORETYPE", "ARMV8")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.geometry.transform import target_to_pan_tilt, pan_tilt_to_vector


class TransformTest(unittest.TestCase):
    def test_straight_ahead(self):
        pan, tilt = target_to_pan_tilt((0.0, 0.0, 100.0), (0.0, 0.0, 0.0))
        self.assertAlmostEqual(pan, 0.0, places=3)
        self.assertAlmostEqual(tilt, 0.0, places=3)

    def test_target_right(self):
        pan, tilt = target_to_pan_tilt((50.0, 0.0, 100.0), (0.0, 0.0, 0.0))
        self.assertGreater(pan, 0.0)
        self.assertAlmostEqual(pan, math.degrees(math.atan2(50, 100)), places=3)

    def test_target_up(self):
        # Camera Y points down, so a target above has negative Y.
        pan, tilt = target_to_pan_tilt((0.0, -50.0, 100.0), (0.0, 0.0, 0.0))
        self.assertGreater(tilt, 0.0)

    def test_pivot_offset(self):
        pan, tilt = target_to_pan_tilt((0.0, 0.0, 100.0), (0.0, 0.0, 20.0))
        self.assertAlmostEqual(pan, 0.0, places=3)
        self.assertAlmostEqual(tilt, 0.0, places=3)

    def test_roundtrip_vector(self):
        vec = pan_tilt_to_vector(10.0, -5.0)
        self.assertAlmostEqual(vec[2], math.cos(math.radians(10)) * math.cos(math.radians(-5)), places=6)


if __name__ == "__main__":
    unittest.main()
