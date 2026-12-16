"""Pointer / servo calibration helpers.

Two calibration tasks are covered:

1. **Mechanical offsets** - the pointer pivot is not at the camera optical
   centre. ``pivot_offset`` in ``system_config.yaml`` stores this translation.
2. **Servo zero / scale** - the geometric angle must be mapped to the servo
   angle so the beam actually hits the target.

This module estimates the zero offsets by averaging the difference between
the *geometrically required* angle and the *servo angle that actually centred
the spot* over several samples. Feed the result back into the config.
"""

import math


def _required_angles(target_cam, pivot_offset):
    x = target_cam[0] - pivot_offset[0]
    y = target_cam[1] - pivot_offset[1]
    z = target_cam[2] - pivot_offset[2]
    horizontal = math.sqrt(x * x + z * z)
    pan = math.degrees(math.atan2(x, z))
    tilt = math.degrees(math.atan2(-y, horizontal))
    return pan, tilt


def estimate_zero_offsets(samples, pivot_offset):
    """Estimate ``(pan_zero, tilt_zero)`` from calibration samples.

    Each sample is a dict with ``target_cam`` (X, Y, Z in cm) and the
    ``servo_pan`` / ``servo_tilt`` angles that visually centred the laser spot.
    """
    pan_diffs = []
    tilt_diffs = []
    for sample in samples:
        pan_req, tilt_req = _required_angles(sample["target_cam"], pivot_offset)
        pan_diffs.append(pan_req - sample["servo_pan"])
        tilt_diffs.append(tilt_req - sample["servo_tilt"])
    if not pan_diffs:
        return 0.0, 0.0
    return sum(pan_diffs) / len(pan_diffs), sum(tilt_diffs) / len(tilt_diffs)


def fit_scale(samples, pivot_offset):
    """Least-squares scale between required and servo angles."""
    pans_req = []
    pans_servo = []
    tilts_req = []
    tilts_servo = []
    for sample in samples:
        pan_req, tilt_req = _required_angles(sample["target_cam"], pivot_offset)
        pans_req.append(pan_req)
        pans_servo.append(sample["servo_pan"])
        tilts_req.append(tilt_req)
        tilts_servo.append(sample["servo_tilt"])

    def _ratio(req, servo):
        num = sum(r * s for r, s in zip(req, servo))
        den = sum(r * r for r in req) or 1.0
        return num / den

    return _ratio(pans_req, pans_servo), _ratio(tilts_req, tilts_servo)
