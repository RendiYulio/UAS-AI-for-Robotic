"""Geometry helpers: 3D coordinates -> pan/tilt angles.

Coordinate conventions
----------------------
Camera frame follows OpenCV: X right, Y **down**, Z forward (all in cm).
The pointer pivot offset is expressed in the same camera frame as
``[x_right, y_down, z_forward]`` cm.

Angles are returned in degrees:
* ``pan``  positive to the right.
* ``tilt`` positive **up**.
"""

import math

import numpy as np


def camera_to_pointer(target_cam, pivot_offset, rotation=None):
    """Express a camera-frame point in the pointer (pivot) frame."""
    point = np.asarray(target_cam, dtype=np.float64)
    pivot = np.asarray(pivot_offset, dtype=np.float64)
    vector = point - pivot
    if rotation is not None:
        vector = np.asarray(rotation, dtype=np.float64).dot(vector)
    return vector


def vector_to_pan_tilt(vector):
    x, y, z = float(vector[0]), float(vector[1]), float(vector[2])
    horizontal = math.sqrt(x * x + z * z)
    pan = math.degrees(math.atan2(x, z))
    tilt = math.degrees(math.atan2(-y, horizontal))
    return pan, tilt


def target_to_pan_tilt(target_cam, pivot_offset, pan_zero=0.0, tilt_zero=0.0,
                       rotation=None):
    vector = camera_to_pointer(target_cam, pivot_offset, rotation=rotation)
    pan, tilt = vector_to_pan_tilt(vector)
    return pan - pan_zero, tilt - tilt_zero


def pan_tilt_to_vector(pan_deg, tilt_deg):
    pan = math.radians(pan_deg)
    tilt = math.radians(tilt_deg)
    x = math.sin(pan) * math.cos(tilt)
    z = math.cos(pan) * math.cos(tilt)
    y = -math.sin(tilt)
    return np.array([x, y, z], dtype=np.float64)


def pixel_to_ray(u, v, intrinsics):
    """Normalised ray (camera frame) for a pixel."""
    p1 = intrinsics.get("P1")
    if p1 is not None:
        fx = float(p1[0, 0])
        fy = float(p1[1, 1])
        cx = float(p1[0, 2])
        cy = float(p1[1, 2])
    else:
        fx = fy = float(intrinsics.get("focal_length_px", 600.0))
        cx = float(intrinsics.get("cx", 320.0))
        cy = float(intrinsics.get("cy", 240.0))
    return np.array([(u - cx) / fx, (v - cy) / fy, 1.0], dtype=np.float64)
