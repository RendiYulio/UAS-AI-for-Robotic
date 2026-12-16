"""Stereo disparity and depth / 3D estimation."""

import numpy as np
import cv2


class StereoDepth(object):
    def __init__(self, config=None, intrinsics=None):
        config = config or {}
        self.num_disparities = int(config.get("num_disparities", 64))
        self.block_size = int(config.get("block_size", 15))
        self.min_depth_cm = float(config.get("min_depth_cm", 20.0))
        self.max_depth_cm = float(config.get("max_depth_cm", 200.0))
        self.intrinsics = intrinsics or {}
        self._stereo = cv2.StereoBM_create(
            numDisparities=self.num_disparities,
            blockSize=self.block_size,
        )

    def set_intrinsics(self, intrinsics):
        self.intrinsics = intrinsics or {}

    def compute_disparity(self, left_rect, right_rect):
        if left_rect is None or right_rect is None:
            return None
        if left_rect.ndim == 3:
            left_gray = cv2.cvtColor(left_rect, cv2.COLOR_BGR2GRAY)
            right_gray = cv2.cvtColor(right_rect, cv2.COLOR_BGR2GRAY)
        else:
            left_gray, right_gray = left_rect, right_rect
        disp = self._stereo.compute(left_gray, right_gray).astype(np.float32) / 16.0
        disp[disp < 0] = 0
        return disp

    def _focal_baseline(self):
        p1 = self.intrinsics.get("P1")
        baseline_cm = self.intrinsics.get("baseline_cm")
        if p1 is not None and baseline_cm:
            fx = float(p1[0, 0])
            return fx, float(baseline_cm)
        fx = self.intrinsics.get("focal_length_px", 600.0)
        return float(fx), float(self.intrinsics.get("baseline_cm", 6.0))

    def depth_cm(self, disparity_value):
        if disparity_value is None or disparity_value <= 0:
            return None
        fx, baseline = self._focal_baseline()
        if fx <= 0:
            return None
        z = fx * baseline / float(disparity_value)
        if z < self.min_depth_cm or z > self.max_depth_cm:
            return None
        return z

    def roi_median_disparity(self, disparity, bbox, min_valid=10):
        """Median disparity inside a bounding box (x, y, w, h)."""
        if disparity is None:
            return None
        x, y, w, h = [int(v) for v in bbox]
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(disparity.shape[1], x + w)
        y1 = min(disparity.shape[0], y + h)
        if x1 <= x0 or y1 <= y0:
            return None
        patch = disparity[y0:y1, x0:x1]
        valid = patch[patch > 0]
        if valid.size < min_valid:
            return None
        return float(np.median(valid))

    def point3d_cm(self, disparity_value, u, v):
        """Return (X, Y, Z) in cm in the camera frame, or None."""
        z = self.depth_cm(disparity_value)
        if z is None:
            return None
        p1 = self.intrinsics.get("P1")
        if p1 is not None:
            fx = float(p1[0, 0])
            fy = float(p1[1, 1])
            cx = float(p1[0, 2])
            cy = float(p1[1, 2])
        else:
            fx = fy = float(self.intrinsics.get("focal_length_px", 600.0))
            cx = float(self.intrinsics.get("cx", 320.0))
            cy = float(self.intrinsics.get("cy", 240.0))
        x = (float(u) - cx) * z / fx
        y = (float(v) - cy) * z / fy
        return x, y, z

    def point3d_from_roi(self, disparity, bbox):
        d = self.roi_median_disparity(disparity, bbox)
        if d is None:
            return None, None
        x, y, w, h = [int(val) for val in bbox]
        u = x + w / 2.0
        v = y + h / 2.0
        point = self.point3d_cm(d, u, v)
        return point, d
