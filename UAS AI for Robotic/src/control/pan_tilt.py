"""High level pan/tilt controller.

The heavy lifting (PWM generation, slew limiting, watchdog) lives on the
Arduino Uno. This class only clamps the requested angles to the configured
mechanical limits and forwards them over the serial link.
"""

from src.control.serial_link import SerialLink


class PanTiltController(object):
    def __init__(self, serial_link, config, logger=None):
        self.link = serial_link
        self.logger = logger
        pan_cfg = config.get("pan_tilt", config)
        self.pan_min = float(pan_cfg.get("pan_min_deg", -80.0))
        self.pan_max = float(pan_cfg.get("pan_max_deg", 80.0))
        self.tilt_min = float(pan_cfg.get("tilt_min_deg", -45.0))
        self.tilt_max = float(pan_cfg.get("tilt_max_deg", 45.0))
        laser_cfg = config.get("laser", {}) or {}
        self.laser_enabled = bool(laser_cfg.get("enabled", False))
        self._last_pan = 0.0
        self._last_tilt = 0.0
        self._laser = False

    @classmethod
    def from_config(cls, config, logger=None):
        serial_cfg = config.get("serial", {})
        link = SerialLink(
            serial_cfg.get("port", "/dev/ttyACM0"),
            baud=serial_cfg.get("baud", 115200),
            timeout=serial_cfg.get("timeout", 1.0),
            logger=logger,
        ).open()
        return cls(link, config, logger=logger)

    @property
    def laser_on(self):
        return self._laser

    def clamp(self, pan_deg, tilt_deg):
        pan = max(self.pan_min, min(self.pan_max, float(pan_deg)))
        tilt = max(self.tilt_min, min(self.tilt_max, float(tilt_deg)))
        return pan, tilt

    def set_angles(self, pan_deg, tilt_deg, laser=None):
        pan, tilt = self.clamp(pan_deg, tilt_deg)
        self._last_pan = pan
        self._last_tilt = tilt
        if laser is not None:
            self._laser = bool(laser)
        if self.laser_enabled:
            return self.link.send_angles(pan, tilt, laser=self._laser)
        return self.link.send_angles(pan, tilt)

    def set_laser(self, on):
        """Turn the laser on/off while holding the current angles."""
        self._laser = bool(on)
        if not self.laser_enabled:
            return None
        return self.link.send_angles(
            self._last_pan, self._last_tilt, laser=self._laser
        )

    def stop(self):
        """SAFE: hold the current position and turn the laser off."""
        self._laser = False
        if self.laser_enabled:
            return self.link.send_angles(self._last_pan, self._last_tilt, laser=0)
        return self.link.send_angles(self._last_pan, self._last_tilt)

    def get_status(self):
        return self.link.get_latest()

    def close(self):
        self.link.close()


def angle_offset_target(pan_target, tilt_target, pan_zero=0.0, tilt_zero=0.0):
    """Apply servo zero offsets to a desired pointer angle."""
    return pan_target - pan_zero, tilt_target - tilt_zero
