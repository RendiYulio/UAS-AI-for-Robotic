"""Unit tests for serial protocol and monocular baseline."""

import os
import sys
import unittest

os.environ.setdefault("OPENBLAS_CORETYPE", "ARMV8")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.control.serial_link import SerialLink, xor_checksum
from src.control.pan_tilt import PanTiltController
from src.detection.monocular import monocular_depth_cm, point3d_monocular


class FakeLink(object):
    def __init__(self):
        self.calls = []

    def send_angles(self, pan, tilt, laser=None):
        self.calls.append((pan, tilt, laser))
        return len(self.calls)

    def get_latest(self):
        return None

    def close(self):
        pass


class SerialProtocolTest(unittest.TestCase):
    def test_xor_checksum(self):
        self.assertEqual(xor_checksum(""), 0)
        self.assertEqual(xor_checksum("A"), 65)

    def test_parse_ack_legacy(self):
        line = "$ACK,7,12.5,-3.0,0,4A"
        parsed = SerialLink.parse_ack(line)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["seq"], 7)
        self.assertAlmostEqual(parsed["pan"], 12.5)
        self.assertAlmostEqual(parsed["tilt"], -3.0)
        self.assertEqual(parsed["state"], 0)
        self.assertIsNone(parsed["laser"])

    def test_parse_ack_with_laser(self):
        line = "$ACK,9,1.0,-2.0,1,0,4A"
        parsed = SerialLink.parse_ack(line)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["seq"], 9)
        self.assertEqual(parsed["laser"], 1)
        self.assertEqual(parsed["state"], 0)

    def test_reject_garbage(self):
        self.assertIsNone(SerialLink.parse_ack("hello"))


class PanTiltLaserTest(unittest.TestCase):
    def _controller(self, enabled=True):
        config = {
            "pan_tilt": {
                "pan_min_deg": -80.0, "pan_max_deg": 80.0,
                "tilt_min_deg": -45.0, "tilt_max_deg": 45.0,
            },
            "laser": {"enabled": enabled},
        }
        link = FakeLink()
        return PanTiltController(link, config), link

    def test_pointing_turns_laser_on(self):
        ctrl, link = self._controller()
        ctrl.set_angles(10, 5, laser=1)
        self.assertEqual(link.calls[-1], (10.0, 5.0, True))

    def test_safe_turns_laser_off(self):
        ctrl, link = self._controller()
        ctrl.set_angles(10, 5, laser=1)
        ctrl.stop()
        self.assertEqual(link.calls[-1], (10.0, 5.0, 0))

    def test_disabled_laser_sends_no_field(self):
        ctrl, link = self._controller(enabled=False)
        ctrl.set_angles(1, 2)
        self.assertEqual(link.calls[-1], (1.0, 2.0, None))


class MonocularTest(unittest.TestCase):
    def test_depth(self):
        # 10 cm object, 100 px wide, fx=500 -> Z = 500*10/100 = 50 cm
        self.assertAlmostEqual(monocular_depth_cm(100, 500, 10), 50.0)

    def test_point3d(self):
        point = point3d_monocular((320, 240), 100, 500, 500, 320, 240, 10)
        self.assertAlmostEqual(point[0], 0.0)
        self.assertAlmostEqual(point[1], 0.0)
        self.assertAlmostEqual(point[2], 50.0)

    def test_invalid(self):
        self.assertIsNone(monocular_depth_cm(0, 500, 10))


if __name__ == "__main__":
    unittest.main()
