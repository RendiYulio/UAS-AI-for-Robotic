"""Stereo camera capture and rectification.

Supported layouts (``system_config.yaml``):

* ``dual`` + ``backend: gst``    - two CSI cameras (IMX219) via ``nvarguscamerasrc``
  (Jetson). ``device_left`` / ``device_right`` are the Argus sensor ids.
* ``dual`` + ``backend: v4l2``   - two independent ``/dev/videoX`` devices.
* ``single_sbs`` + ``backend: v4l2`` - one device with left/right side-by-side.

For ``dual`` mode ``width`` / ``height`` are the **per-eye** resolution.
For ``single_sbs`` mode ``width`` is the full side-by-side width.
"""

import numpy as np
import cv2


def _to_matrix(value):
    return np.array(value, dtype=np.float64)


class StereoCamera(object):
    def __init__(self, config, calibration=None, logger=None):
        self.config = config
        self.calibration = calibration or {}
        self.logger = logger
        self.mode = self.config.get("mode", "dual")
        self.backend = self.config.get("backend", "v4l2")
        self.process_width = self.config.get("process_width")
        self.process_height = self.config.get("process_height")
        self._cap_left = None
        self._cap_right = None
        self._maps = None
        self._maps_size = None
        self._intrinsics = None

    # ------------------------------------------------------------------ open
    def open(self):
        width = int(self.config.get("width", 1280))
        height = int(self.config.get("height", 720))
        fps = int(self.config.get("fps", 30))

        if self.mode == "dual":
            dev_l = int(self.config.get("device_left", 0))
            dev_r = int(self.config.get("device_right", 1))
            if self.backend == "gst":
                from .gst_capture import GstCapture
                flip = int(self.config.get("flip_method", 0))
                out_w = int(self.process_width) if self.process_width else width
                out_h = int(self.process_height) if self.process_height else height
                self._cap_left = GstCapture(
                    dev_l, width, height, fps,
                    out_width=out_w, out_height=out_h,
                    flip_method=flip,
                ).open()
                self._cap_right = GstCapture(
                    dev_r, width, height, fps,
                    out_width=out_w, out_height=out_h,
                    flip_method=flip,
                ).open()
            else:
                self._cap_left = cv2.VideoCapture(dev_l)
                self._cap_right = cv2.VideoCapture(dev_r)
                for cap in (self._cap_left, self._cap_right):
                    cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
                    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
                    cap.set(cv2.CAP_PROP_FPS, fps)
        else:
            dev = int(self.config.get("device_id", 0))
            self._cap_left = cv2.VideoCapture(dev)
            self._cap_left.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            self._cap_left.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
            self._cap_left.set(cv2.CAP_PROP_FPS, fps)
        return self

    # ------------------------------------------------------------------ read
    def read(self):
        if self.mode == "dual":
            left, right = self._read_dual()
        else:
            left, right = self._read_sbs()
        return self._downscale(left, right)

    def _downscale(self, left, right):
        if left is None or right is None:
            return left, right
        if not self.process_width or not self.process_height:
            return left, right
        pw = int(self.process_width)
        ph = int(self.process_height)
        if (left.shape[1], left.shape[0]) == (pw, ph):
            return left, right
        return cv2.resize(left, (pw, ph)), cv2.resize(right, (pw, ph))

    def _grab(self, cap):
        if self.backend == "gst":
            return cap.read()
        ok, frame = cap.read()
        return frame if ok else None

    def _read_sbs(self):
        ok, frame = self._cap_left.read()
        if not ok or frame is None:
            return None, None
        width = frame.shape[1] // 2
        left = frame[:, :width].copy()
        right = frame[:, width:2 * width].copy()
        return left, right

    def _read_dual(self):
        left = self._grab(self._cap_left)
        right = self._grab(self._cap_right)
        if left is None or right is None:
            return None, None
        if left.shape[:2] != right.shape[:2]:
            right = cv2.resize(right, (left.shape[1], left.shape[0]))
        return left, right

    # ----------------------------------------------------------- rectification
    def _build_maps(self, eye_size):
        if self._maps is not None and self._maps_size == eye_size:
            return
        cal = self.calibration
        if (not cal or "camera_matrix_left" not in cal or not cal.get("rms")):
            # Missing or placeholder calibration: skip rectification.
            self._maps = None
            return
        try:
            k1 = _to_matrix(cal["camera_matrix_left"])
            d1 = _to_matrix(cal["dist_coeffs_left"])
            k2 = _to_matrix(cal["camera_matrix_right"])
            d2 = _to_matrix(cal["dist_coeffs_right"])
            rot = _to_matrix(cal["R"])
            trans = _to_matrix(cal["T"]).reshape(3, 1)
            calib_size = tuple(int(v) for v in cal.get("image_size", [640, 480]))
        except (KeyError, TypeError, ValueError):
            self._maps = None
            return

        w, h = eye_size
        # Scale intrinsics if the calibration resolution differs from capture.
        sx = float(w) / float(calib_size[0])
        sy = float(h) / float(calib_size[1])
        scale = np.diag([sx, sy, 1.0])
        k1 = scale.dot(k1)
        k2 = scale.dot(k2)

        r1, r2, p1, p2, q, _, _ = cv2.stereoRectify(
            k1, d1, k2, d2, (w, h), rot, trans,
            flags=cv2.CALIB_ZERO_DISPARITY, alpha=0
        )
        map1x, map1y = cv2.initUndistortRectifyMap(
            k1, d1, r1, p1, (w, h), cv2.CV_16SC2
        )
        map2x, map2y = cv2.initUndistortRectifyMap(
            k2, d2, r2, p2, (w, h), cv2.CV_16SC2
        )
        self._maps = (map1x, map1y, map2x, map2y)
        self._maps_size = eye_size
        self._intrinsics = {
            "P1": p1,
            "P2": p2,
            "Q": q,
            "baseline_cm": float(np.linalg.norm(trans)) / 10.0,
        }

    @property
    def intrinsics(self):
        if self._intrinsics is None:
            cal = self.calibration
            if cal and "image_size" in cal:
                w, h = int(cal["image_size"][0]), int(cal["image_size"][1])
                self._build_maps((w, h))
        return self._intrinsics

    def rectify_pair(self, left, right):
        if left is None or right is None:
            return left, right
        eye_size = (left.shape[1], left.shape[0])
        self._build_maps(eye_size)
        if self._maps is None:
            return left, right
        map1x, map1y, map2x, map2y = self._maps
        left_rect = cv2.remap(left, map1x, map1y, cv2.INTER_LINEAR)
        right_rect = cv2.remap(right, map2x, map2y, cv2.INTER_LINEAR)
        return left_rect, right_rect

    # ----------------------------------------------------------------- close
    def release(self):
        for cap in (self._cap_left, self._cap_right):
            if cap is not None:
                cap.release()
