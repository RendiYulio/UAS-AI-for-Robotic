"""Closed-loop laser spot feedback.

The fixed stereo camera can observe both the target and the laser dot. After
the open-loop geometric pointing we compute the residual pixel error between
the laser spot and the target centre and convert it into a small pan/tilt
correction. This compensates for mechanical/calibration offsets.
"""

import math


class SpotFeedback(object):
    def __init__(self, config):
        cfg = config or {}
        self.enabled = bool(cfg.get("enabled", True))
        self.kp_pan = float(cfg.get("kp_pan", 0.05))
        self.kp_tilt = float(cfg.get("kp_tilt", 0.05))
        self.deadband_px = float(cfg.get("deadband_px", 5.0))
        self.max_iterations = int(cfg.get("max_iterations", 10))
        self.pan_sign = float(cfg.get("pan_sign", 1.0))
        self.tilt_sign = float(cfg.get("tilt_sign", 1.0))
        self._iterations = 0

    def reset(self):
        self._iterations = 0

    def error(self, target_centroid, spot_centroid):
        if target_centroid is None or spot_centroid is None:
            return None
        ex = float(target_centroid[0]) - float(spot_centroid[0])
        ey = float(target_centroid[1]) - float(spot_centroid[1])
        return ex, ey

    def correction(self, target_centroid, spot_centroid):
        """Return (d_pan, d_tilt) in degrees or ``None`` when converged."""
        if not self.enabled:
            return None
        err = self.error(target_centroid, spot_centroid)
        if err is None:
            return None
        ex, ey = err
        if math.hypot(ex, ey) <= self.deadband_px:
            return None
        if self._iterations >= self.max_iterations:
            return None
        self._iterations += 1
        # Spot right of target -> pan left (negative). Spot below -> tilt up.
        d_pan = self.pan_sign * self.kp_pan * ex
        d_tilt = -self.tilt_sign * self.kp_tilt * ey
        return d_pan, d_tilt

    def distance_px(self, target_centroid, spot_centroid):
        err = self.error(target_centroid, spot_centroid)
        if err is None:
            return None
        return math.hypot(err[0], err[1])
