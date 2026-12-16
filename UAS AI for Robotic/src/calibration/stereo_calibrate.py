"""Stereo camera calibration from a chessboard image set.

Usage::

    python -m src.calibration.stereo_calibrate \
        --images-dir data/calibration_images \
        --output config/stereo_calibration.yaml

Images must be named ``left_<index>.png`` and ``right_<index>.png`` with the
same indices (produced by ``tools/capture_calib_images.py``).
"""

import argparse
import glob
import os
import re
import sys

os.environ.setdefault("OPENBLAS_CORETYPE", "ARMV8")

import cv2
import numpy as np
import yaml

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def _index(path):
    match = re.search(r"(\d+)", os.path.basename(path))
    return int(match.group(1)) if match else -1


def find_pairs(images_dir):
    lefts = sorted(glob.glob(os.path.join(images_dir, "left_*.png")), key=_index)
    pairs = []
    for left in lefts:
        idx = os.path.basename(left).replace("left_", "").replace(".png", "")
        right = os.path.join(images_dir, "right_%s.png" % idx)
        if os.path.exists(right):
            pairs.append((left, right))
    return pairs


def _find_corners(gray, pattern_size, detect_width):
    """Detect a chessboard on a downscaled copy and scale corners back."""
    height, width = gray.shape[:2]
    scale = 1.0
    small = gray
    if detect_width and width > detect_width:
        scale = float(detect_width) / float(width)
        small = cv2.resize(gray, (int(detect_width), int(round(height * scale))))
    flags = (cv2.CALIB_CB_ADAPTIVE_THRESH | cv2.CALIB_CB_NORMALIZE_IMAGE)
    found, corners = cv2.findChessboardCorners(small, pattern_size, flags)
    if found and corners is not None and scale != 1.0:
        corners = corners / scale
    return found, corners


def calibrate(pairs, pattern_size, square_size, output, detect_width=960):
    cols, rows = pattern_size
    objp = np.zeros((rows * cols, 3), np.float32)
    objp[:, :2] = np.mgrid[0:cols, 0:rows].T.reshape(-1, 2) * square_size

    obj_points = []
    img_points_left = []
    img_points_right = []
    image_size = None

    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.001)

    for left_path, right_path in pairs:
        left = cv2.imread(left_path, cv2.IMREAD_GRAYSCALE)
        right = cv2.imread(right_path, cv2.IMREAD_GRAYSCALE)
        if left is None or right is None:
            continue
        image_size = (left.shape[1], left.shape[0])
        found_l, corners_l = _find_corners(left, pattern_size, detect_width)
        found_r, corners_r = _find_corners(right, pattern_size, detect_width)
        if not (found_l and found_r):
            print("[SKIP] corners not found: %s / %s" % (left_path, right_path))
            continue
        corners_l = cv2.cornerSubPix(left, corners_l, (11, 11), (-1, -1), criteria)
        corners_r = cv2.cornerSubPix(right, corners_r, (11, 11), (-1, -1), criteria)
        obj_points.append(objp)
        img_points_left.append(corners_l)
        img_points_right.append(corners_r)

    if len(obj_points) < 5:
        raise SystemExit("Need at least 5 valid pairs, got %d" % len(obj_points))

    print("[INFO] Calibrating individual cameras (%d pairs)..." % len(obj_points))
    _, k1, d1, _, _ = cv2.calibrateCamera(obj_points, img_points_left, image_size, None, None)
    _, k2, d2, _, _ = cv2.calibrateCamera(obj_points, img_points_right, image_size, None, None)

    flags = cv2.CALIB_FIX_INTRINSIC
    rms, k1, d1, k2, d2, rot, trans, _, _ = cv2.stereoCalibrate(
        obj_points, img_points_left, img_points_right,
        k1, d1, k2, d2, image_size,
        criteria=criteria, flags=flags,
    )

    r1, r2, p1, p2, q, _, _ = cv2.stereoRectify(
        k1, d1, k2, d2, image_size, rot, trans,
        flags=cv2.CALIB_ZERO_DISPARITY, alpha=0,
    )

    data = {
        "camera_matrix_left": k1.tolist(),
        "dist_coeffs_left": d1.flatten().tolist(),
        "camera_matrix_right": k2.tolist(),
        "dist_coeffs_right": d2.flatten().tolist(),
        "R": rot.tolist(),
        "T": trans.flatten().tolist(),
        "Q": q.tolist(),
        "image_size": list(image_size),
        "baseline_cm": float(np.linalg.norm(trans)) / 10.0,
        "focal_length_px": float(k1[0, 0]),
        "rms": float(rms),
        "R1": r1.tolist(),
        "R2": r2.tolist(),
        "P1": p1.tolist(),
        "P2": p2.tolist(),
    }

    with open(output, "w") as handle:
        yaml.safe_dump(data, handle, default_flow_style=False)
    print("[INFO] RMS reprojection error: %.4f" % rms)
    print("[INFO] Baseline: %.2f cm" % data["baseline_cm"])
    print("[INFO] Saved calibration to %s" % output)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Stereo chessboard calibration")
    parser.add_argument("--images-dir", default="data/calibration_images")
    parser.add_argument("--cols", type=int, default=9)
    parser.add_argument("--rows", type=int, default=6)
    parser.add_argument("--square-size", type=float, default=2.5,
                        help="Chessboard square size in cm")
    parser.add_argument("--output", default="config/stereo_calibration.yaml")
    parser.add_argument("--detect-width", type=int, default=960,
                        help="Downscale width used for corner detection (px)")
    args = parser.parse_args(argv)

    pairs = find_pairs(args.images_dir)
    print("[INFO] Found %d image pairs" % len(pairs))
    calibrate(pairs, (args.cols, args.rows), args.square_size, args.output,
              detect_width=args.detect_width)


if __name__ == "__main__":
    main()
