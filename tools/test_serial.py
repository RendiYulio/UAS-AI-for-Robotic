"""Quick serial link test between Jetson and Arduino Uno.

Usage::

    python3 tools/test_serial.py --pan 20 --tilt 10

Sends a command and prints the ACK returned by the Arduino.
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.utils.config import load_system_config
from src.control.serial_link import SerialLink, find_serial_port


def main(argv=None):
    parser = argparse.ArgumentParser(description="Test Jetson <-> Arduino serial")
    parser.add_argument("--port", default="")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--pan", type=float, default=20.0)
    parser.add_argument("--tilt", type=float, default=10.0)
    parser.add_argument("--laser", choices=["on", "off", "keep"], default="keep",
                        help="Laser state sent with the command (KY-008)")
    args = parser.parse_args(argv)

    config = load_system_config().get("serial", {})
    port = args.port or find_serial_port(config.get("port"))
    print("[INFO] Using port: %s @ %d" % (port, args.baud))

    laser_map = {"on": True, "off": False, "keep": None}
    laser = laser_map[args.laser]

    link = SerialLink(port, baud=args.baud).open()
    try:
        seq = link.send_angles(args.pan, args.tilt, laser=laser)
        print("[INFO] Sent command seq=%s pan=%.1f tilt=%.1f laser=%s"
              % (seq, args.pan, args.tilt, args.laser))
        deadline = time.time() + 3.0
        while time.time() < deadline:
            ack = link.get_latest()
            if ack is not None and ack["seq"] == seq:
                print("[OK] ACK:", ack["raw"])
                print("[OK] laser state in ACK:", ack.get("laser"))
                return 0
            time.sleep(0.05)
        print("[WARN] No matching ACK within 3s. Latest: %s" % link.get_latest())
        return 1
    finally:
        link.close()


if __name__ == "__main__":
    sys.exit(main())
