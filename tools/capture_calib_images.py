"""Capture stereo image pairs of a chessboard for calibration.

Two modes:

* **Manual** (default): SPACE = save pair, Q / ESC = quit.
* **Auto** (``--auto``): continuously looks for the chessboard in *both*
  cameras and saves a pair whenever it is found and has moved. No keyboard
  needed, works headless. Useful when driving the Jetson over SSH.

Detection is performed on a downscaled grayscale copy (``--detect-width``) so
high-resolution capture (1080p) stays responsive; the saved PNGs keep the full
capture resolution.

Examples::

    # Auto, full sensor resolution, live preview, stop after 15 pairs or 300 s
    python3 tools/capture_calib_images.py --auto --preview --full-res \
        --max-pairs 15 --timeout 300

    # Manual with preview window
    python3 tools/capture_calib_images.py
"""

import argparse
import os
import sys
import time

os.environ.setdefault("OPENBLAS_CORETYPE", "ARMV8")
os.environ.setdefault("QT_X11_NO_MITSHM", "1")

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.utils.config import load_system_config, load_stereo_calibration
from src.camera.stereo_camera import StereoCamera

CHESS_FLAGS = (cv2.CALIB_CB_ADAPTIVE_THRESH |
               cv2.CALIB_CB_NORMALIZE_IMAGE |
               cv2.CALIB_CB_FAST_CHECK)


def _save_pair(out_dir, index, left, right):
    left_path = os.path.join(out_dir, "left_%03d.png" % index)
    right_path = os.path.join(out_dir, "right_%03d.png" % index)
    cv2.imwrite(left_path, left)
    cv2.imwrite(right_path, right)
    return left_path, right_path


def _mean_move(corners, previous):
    if previous is None or previous.shape != corners.shape:
        return 9999.0
    delta = corners.reshape(-1, 2) - previous.reshape(-1, 2)
    return float(np.mean(np.linalg.norm(delta, axis=1)))


def _find_corners(gray, pattern, detect_width, flags=CHESS_FLAGS):
    """Detect a chessboard on a downscaled copy and scale corners back."""
    height, width = gray.shape[:2]
    scale = 1.0
    small = gray
    if detect_width and width > detect_width:
        scale = float(detect_width) / float(width)
        small = cv2.resize(gray, (int(detect_width), int(round(height * scale))))
    found, corners = cv2.findChessboardCorners(small, pattern, flags)
    if found and corners is not None and scale != 1.0:
        corners = corners / scale
    return found, corners


def _preview_pair(left, right, text, color, max_width=1280):
    view = cv2.hconcat([left, right])
    if view.shape[1] > max_width:
        scale = float(max_width) / float(view.shape[1])
        view = cv2.resize(view, (int(view.shape[1] * scale),
                                 int(view.shape[0] * scale)))
    cv2.putText(view, text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
    return view


def run_auto(camera, args, start_index):
    pattern = (args.cols, args.rows)
    index = start_index
    saved = 0
    last_corners = None
    last_save = 0.0
    start = time.time()
    last_status = 0.0
    preview = args.preview
    print("[INFO] AUTO mode: looking for %dx%d board. Move it around the view."
          % pattern, flush=True)
    print("[INFO] Detection width: %d px (saved images keep capture resolution)."
          % args.detect_width, flush=True)

    try:
        while True:
            now = time.time()
            if args.max_pairs and saved >= args.max_pairs:
                print("[INFO] Reached max pairs (%d)." % args.max_pairs, flush=True)
                break
            if args.timeout and (now - start) >= args.timeout:
                print("[INFO] Timeout reached.", flush=True)
                break

            left, right = camera.read()
            if left is None or right is None:
                if now - last_status >= 2.0:
                    print("[INFO] waiting for camera... elapsed=%.0fs"
                          % (now - start), flush=True)
                    last_status = now
                time.sleep(0.02)
                continue

            gray_l = cv2.cvtColor(left, cv2.COLOR_BGR2GRAY)
            gray_r = cv2.cvtColor(right, cv2.COLOR_BGR2GRAY)
            found_l, corners_l = _find_corners(gray_l, pattern, args.detect_width)
            found_r, corners_r = _find_corners(gray_r, pattern, args.detect_width)

            if found_l and found_r and (now - last_save) >= args.interval:
                if _mean_move(corners_l, last_corners) >= args.min_move:
                    _save_pair(args.out, index, left, right)
                    print("[SAVED %d] left_%03d.png / right_%03d.png"
                          % (index, index, index), flush=True)
                    index += 1
                    saved += 1
                    last_corners = corners_l.copy()
                    last_save = now

            if now - last_status >= 2.0:
                state = "BOARD OK" if (found_l and found_r) else "searching..."
                print("[INFO] saved=%d elapsed=%.0fs  %s"
                      % (saved, now - start, state), flush=True)
                last_status = now

            if preview:
                try:
                    color = (0, 255, 0) if (found_l and found_r) else (0, 0, 255)
                    view = _preview_pair(left, right, "saved=%d" % saved, color)
                    cv2.imshow("Calibration auto-capture (Q=quit)", view)
                    if (cv2.waitKey(1) & 0xFF) in (ord('q'), 27):
                        break
                except cv2.error:
                    print("[WARN] Preview unavailable (no display). "
                          "Continuing headless.", flush=True)
                    preview = False
    finally:
        camera.release()
        cv2.destroyAllWindows()
    print("[INFO] Captured %d new pairs (total index %d)." % (saved, index),
          flush=True)
    return saved


def run_manual(camera, args, index):
    print("[INFO] Manual mode: SPACE=save  Q/ESC=quit", flush=True)
    try:
        while True:
            left, right = camera.read()
            if left is None:
                print("[WARN] Camera read failed")
                break
            view = _preview_pair(left, right, "pairs saved: %d" % index,
                                 (0, 255, 0))
            cv2.imshow("Capture calibration (SPACE=save, Q=quit)", view)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord('q'), 27):
                break
            if key == ord(' '):
                left_path, right_path = _save_pair(args.out, index, left, right)
                print("[INFO] Saved %s / %s" % (left_path, right_path))
                index += 1
    finally:
        camera.release()
        cv2.destroyAllWindows()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Capture calibration image pairs")
    parser.add_argument("--out", default="data/calibration_images")
    parser.add_argument("--full-res", action="store_true",
                        help="Save at capture resolution (e.g. 1920x1080)")
    parser.add_argument("--auto", action="store_true", help="Automatic mode")
    parser.add_argument("--preview", action="store_true", help="Show preview window")
    parser.add_argument("--cols", type=int, default=9)
    parser.add_argument("--rows", type=int, default=6)
    parser.add_argument("--detect-width", type=int, default=960,
                        help="Downscale width used for corner detection")
    parser.add_argument("--interval", type=float, default=1.0,
                        help="Minimum seconds between auto saves")
    parser.add_argument("--min-move", type=float, default=25.0,
                        help="Minimum corner movement (px) to save a new pose")
    parser.add_argument("--max-pairs", type=int, default=15)
    parser.add_argument("--timeout", type=float, default=300.0,
                        help="Auto mode timeout seconds (0 = none)")
    parser.add_argument("--clear", action="store_true",
                        help="Delete existing calibration images first")
    args = parser.parse_args(argv)

    if not os.path.isdir(args.out):
        os.makedirs(args.out)
    if args.clear:
        for name in os.listdir(args.out):
            if name.startswith(("left_", "right_")) and name.endswith(".png"):
                os.remove(os.path.join(args.out, name))

    config = load_system_config()
    calibration = load_stereo_calibration()
    camera_cfg = dict(config.get("camera", {}))
    if args.full_res:
        camera_cfg["process_width"] = None
        camera_cfg["process_height"] = None
    camera = StereoCamera(camera_cfg, calibration).open()

    existing = [f for f in os.listdir(args.out) if f.startswith("left_")]
    index = len(existing)
    print("[INFO] Saving to %s (starting index %d)" % (args.out, index), flush=True)

    if args.auto:
        run_auto(camera, args, index)
    else:
        run_manual(camera, args, index)


if __name__ == "__main__":
    main()
