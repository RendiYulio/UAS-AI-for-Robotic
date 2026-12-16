"""Serial communication link between the Jetson Nano and the Arduino Uno.

Protocol (line based, XOR checksum)::

    Jetson -> Arduino : $CMD,<seq>,<pan_deg>,<tilt_deg>[,<laser>],<CHECKSUM>\\n
    Arduino -> Jetson : $ACK,<seq>,<pan_deg>,<tilt_deg>,<laser>,<state>,<CHECKSUM>\\n

``<laser>`` is ``0``/``1`` (optional in commands; omitted means "keep current").
The ACK always carries the laser state. The parser also accepts the legacy
6-field ACK (``$ACK,seq,pan,tilt,state,CHK``) for backward compatibility.

The checksum is the XOR of every character of the message *before* the final
",<CHECKSUM>" field, matching ``calculateChecksum`` in the Arduino firmware.
"""

import glob
import os
import threading
import time

import serial


def find_serial_port(preferred=None):
    """Return an existing serial device.

    Checks the configured ``preferred`` port first, then falls back to the
    usual Arduino/CH340 device names (``/dev/ttyACM*`` and ``/dev/ttyUSB*``).
    """
    candidates = []
    if preferred:
        candidates.append(preferred)
    candidates.extend(sorted(glob.glob("/dev/ttyACM*")))
    candidates.extend(sorted(glob.glob("/dev/ttyUSB*")))
    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate
    return preferred


def port_access_hint(port):
    return (
        "Cannot access %s. Add your user to the 'dialout' group and re-login:\n"
        "    sudo usermod -aG dialout $USER\n"
        "then log out / log in (or reboot)." % port
    )


def xor_checksum(text):
    """Return the XOR checksum of ``text`` as an integer."""
    value = 0
    for char in text:
        value ^= ord(char)
    return value & 0xFF


class SerialLink(object):
    def __init__(self, port, baud=115200, timeout=1.0, logger=None):
        self.port = port
        self.baud = baud
        self.timeout = timeout
        self.logger = logger
        self._seq = 0
        self._serial = None
        self._lock = threading.Lock()
        self._latest = None
        self._running = False
        self._reader = None
        self.last_error = None

    # ------------------------------------------------------------------ open
    def open(self):
        self.port = find_serial_port(self.port)
        try:
            self._serial = serial.Serial(
                self.port, self.baud, timeout=0.1, write_timeout=0.5
            )
        except serial.SerialException as exc:
            message = str(exc)
            if "denied" in message.lower() or "permission" in message.lower():
                message = port_access_hint(self.port)
            raise serial.SerialException(message)
        time.sleep(2.0)  # Arduino resets when the serial port is opened.
        self._serial.reset_input_buffer()
        self._running = True
        self._reader = threading.Thread(target=self._read_loop)
        self._reader.daemon = True
        self._reader.start()
        return self

    def is_open(self):
        return self._serial is not None and self._serial.is_open

    # ----------------------------------------------------------------- send
    def send_angles(self, pan_deg, tilt_deg, laser=None):
        if not self.is_open():
            return None
        with self._lock:
            self._seq = (self._seq + 1) % 1000000
            seq = self._seq
            if laser is None:
                base = "$CMD,%d,%.2f,%.2f" % (seq, pan_deg, tilt_deg)
            else:
                base = "$CMD,%d,%.2f,%.2f,%d" % (
                    seq, pan_deg, tilt_deg, 1 if laser else 0
                )
            checksum = xor_checksum(base)
            line = "%s,%02X\n" % (base, checksum)
            try:
                self._serial.write(line.encode("ascii"))
            except serial.SerialException as exc:
                self.last_error = str(exc)
                return None
        return seq

    # ----------------------------------------------------------------- read
    def _read_loop(self):
        while self._running and self.is_open():
            try:
                raw = self._serial.readline()
            except serial.SerialException as exc:
                self.last_error = str(exc)
                time.sleep(0.1)
                continue
            if not raw:
                continue
            line = raw.decode("ascii", errors="ignore").strip()
            parsed = self.parse_ack(line)
            if parsed is not None:
                self._latest = parsed

    @staticmethod
    def _optional_float(text):
        try:
            return float(text)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def parse_ack(line):
        if not line.startswith("$ACK,"):
            return None
        parts = line.split(",")
        if len(parts) < 6:
            return None
        try:
            if len(parts) >= 7:
                # New 7-field ACK: seq,pan,tilt,laser,state,checksum
                return {
                    "seq": int(parts[1]),
                    "pan": SerialLink._optional_float(parts[2]),
                    "tilt": SerialLink._optional_float(parts[3]),
                    "laser": int(parts[4]),
                    "state": int(parts[5]),
                    "checksum": parts[6],
                    "raw": line,
                    "received_at": time.time(),
                }
            # Legacy 6-field ACK: seq,pan,tilt,state,checksum
            return {
                "seq": int(parts[1]),
                "pan": SerialLink._optional_float(parts[2]),
                "tilt": SerialLink._optional_float(parts[3]),
                "laser": None,
                "state": int(parts[4]),
                "checksum": parts[5],
                "raw": line,
                "received_at": time.time(),
            }
        except (ValueError, IndexError):
            return None

    def get_latest(self):
        return self._latest

    # ---------------------------------------------------------------- close
    def close(self):
        self._running = False
        if self._reader is not None:
            self._reader.join(timeout=1.0)
        if self._serial is not None:
            try:
                self._serial.close()
            except serial.SerialException:
                pass
            self._serial = None
