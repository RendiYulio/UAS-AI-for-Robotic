"""End-to-end entry point for the UAS AI for Robotics target pointer.

Pipeline:
    Stereo Camera -> Rectify -> Colour Detection -> User Selection
    -> Disparity / Depth -> 3D Localisation -> Coordinate Transform
    -> Pan/Tilt Angles -> Arduino (serial) -> Laser Spot Feedback
"""

import argparse
import os
import sys
import time

# Fix OpenBLAS CPU detection on Jetson (prevents "Illegal instruction" in numpy).
os.environ.setdefault("OPENBLAS_CORETYPE", "ARMV8")

import cv2

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.utils.config import load_system_config, load_target_config, load_stereo_calibration
from src.camera.stereo_camera import StereoCamera
from src.depth.stereo_depth import StereoDepth
from src.detection.detector import TargetDetector
from src.detection.target_selector import TargetSelector
from src.geometry.transform import target_to_pan_tilt
from src.control.spot_feedback import SpotFeedback
from src.ui.display import Display
from src.ui.logger import CSVLogger

try:
    from src.control.pan_tilt import PanTiltController
    HAS_SERIAL = True
except ImportError:  # pragma: no cover - pyserial missing on dev machines
    PanTiltController = None
    HAS_SERIAL = False


class DummyPanTilt(object):
    """Fallback controller so the vision pipeline can run without hardware."""

    def __init__(self):
        self.pan = 0.0
        self.tilt = 0.0
        self.laser = False
        self.laser_enabled = False

    @property
    def laser_on(self):
        return self.laser

    def set_angles(self, pan, tilt, laser=None):
        self.pan = pan
        self.tilt = tilt
        if laser is not None:
            self.laser = bool(laser)
        return None

    def set_laser(self, on):
        self.laser = bool(on)
        return None

    def stop(self):
        self.laser = False
        return None

    def get_status(self):
        return None

    def close(self):
        pass


def build_pan_tilt(config, use_serial):
    if use_serial and HAS_SERIAL:
        try:
            return PanTiltController.from_config(config), True
        except Exception as exc:  # noqa: BLE001
            print("[WARN] Serial link failed (%s). Running without hardware." % exc)
    return DummyPanTilt(), False


def build_controller(config, args):
    return build_pan_tilt(config, not args.no_serial)


def process_frame(frame, state):
    camera = state["camera"]
    depth = state["depth"]
    detector = state["detector"]
    selector = state["selector"]
    spot_fb = state["spot_fb"]
    pan_tilt = state["pan_tilt"]
    pan_cfg = state["pan_cfg"]
    pivot_offset = state["pivot_offset"]
    pan_zero = state["pan_zero"]
    tilt_zero = state["tilt_zero"]
    laser_master = state.get("laser_master", True)
    hardware_laser = bool(getattr(pan_tilt, "laser_enabled", False))
    laser_on = False

    left, right = camera.read()
    if left is None:
        return None, {"status": "NO CAMERA"}, None

    left_rect, right_rect = camera.rectify_pair(left, right)
    detections = detector.detect(left_rect)
    selected = selector.choose(detections)

    info = {
        "status": "SAFE",
        "target": "-",
        "distance": "-",
        "point3d": "-",
        "angles": "-",
        "laser": "N/A",
    }

    laser_spot = detector.detect_laser_spot(left_rect)
    record = None

    if selected is None:
        pan_tilt.stop()
        spot_fb.reset()
        info["status"] = "SAFE (no target)"
    else:
        info["target"] = "%s [%s]" % (selected["name"], selected["key"])
        disparity = depth.compute_disparity(left_rect, right_rect)
        point, disp_value = depth.point3d_from_roi(disparity, selected["bbox"])
        if point is None:
            pan_tilt.stop()
            spot_fb.reset()
            info["status"] = "SAFE (invalid depth)"
        else:
            pan, tilt = target_to_pan_tilt(
                point, pivot_offset, pan_zero=pan_zero, tilt_zero=tilt_zero
            )
            if laser_spot is not None:
                correction = spot_fb.correction(selected["centroid"], laser_spot["centroid"])
                if correction is not None:
                    pan += correction[0]
                    tilt += correction[1]
            # Laser ON only while actively pointing (master switch respected).
            laser_on = hardware_laser and laser_master
            pan_tilt.set_angles(pan, tilt, laser=1 if laser_on else 0)

            spot_err = spot_fb.distance_px(
                selected["centroid"],
                laser_spot["centroid"] if laser_spot else None,
            )
            if spot_err is not None and spot_err <= spot_fb.deadband_px:
                info["status"] = "LOCK"
            else:
                info["status"] = "POINTING"

            info["distance"] = "%.1f cm" % point[2]
            info["point3d"] = "(%.1f, %.1f, %.1f) cm" % (point[0], point[1], point[2])
            info["angles"] = "pan=%.1f deg, tilt=%.1f deg" % (pan, tilt)

            record = {
                "target": selected["name"],
                "key": selected["key"],
                "center_x": round(selected["centroid"][0], 2),
                "center_y": round(selected["centroid"][1], 2),
                "bbox_w": selected["bbox"][2],
                "bbox_h": selected["bbox"][3],
                "disparity": round(disp_value, 3) if disp_value else "",
                "depth_cm": round(point[2], 2),
                "x_cm": round(point[0], 2),
                "y_cm": round(point[1], 2),
                "z_cm": round(point[2], 2),
                "pan_deg": round(pan, 2),
                "tilt_deg": round(tilt, 2),
                "spot_x": round(laser_spot["centroid"][0], 2) if laser_spot else "",
                "spot_y": round(laser_spot["centroid"][1], 2) if laser_spot else "",
                "spot_error_px": round(spot_err, 2) if spot_err is not None else "",
                "laser": "ON" if laser_on else "OFF",
                "status": info["status"],
            }

    if not hardware_laser:
        info["laser"] = "N/A (no hardware)"
    elif not laser_master:
        info["laser"] = "OFF (master)"
    else:
        info["laser"] = "ON" if laser_on else "OFF"

    display = state["display"]
    display.draw_detections(left_rect, detections, selector.selected_key, laser_spot)
    if laser_spot is not None and selected is not None:
        cv2.line(left_rect,
                 (int(selected["centroid"][0]), int(selected["centroid"][1])),
                 (int(laser_spot["centroid"][0]), int(laser_spot["centroid"][1])),
                 (0, 255, 0), 1)
    return left_rect, info, record


def main(argv=None):
    parser = argparse.ArgumentParser(description="UAS AI for Robotics target pointer")
    parser.add_argument("--no-serial", action="store_true",
                        help="Run without Arduino hardware (vision only)")
    parser.add_argument("--log", default="",
                        help="Path to CSV output for measurements")
    parser.add_argument("--no-display", action="store_true",
                        help="Do not open the OpenCV window")
    parser.add_argument("--max-frames", type=int, default=0,
                        help="Stop after N processed frames (0 = run forever)")
    args = parser.parse_args(argv)

    system_cfg = load_system_config()
    target_cfg = load_target_config()
    calibration = load_stereo_calibration()

    camera = StereoCamera(system_cfg.get("camera", {}), calibration).open()
    intrinsics = camera.intrinsics or {
        "focal_length_px": calibration.get("focal_length_px", 600.0),
        "baseline_cm": calibration.get("baseline_cm", 6.0),
    }
    depth = StereoDepth(system_cfg.get("depth", {}), intrinsics)
    detector = TargetDetector(target_cfg)
    selector = TargetSelector(detector.order)
    spot_fb = SpotFeedback(system_cfg.get("spot_feedback", {}))
    pan_tilt, using_serial = build_controller(system_cfg, args)
    display = Display()

    pan_cfg = system_cfg.get("pan_tilt", {})
    pivot_offset = pan_cfg.get("pivot_offset", [0.0, 0.0, 0.0])
    pan_zero = float(pan_cfg.get("pan_zero_offset", 0.0))
    tilt_zero = float(pan_cfg.get("tilt_zero_offset", 0.0))

    logger = CSVLogger(args.log) if args.log else None

    state = {
        "camera": camera,
        "depth": depth,
        "detector": detector,
        "selector": selector,
        "spot_fb": spot_fb,
        "pan_tilt": pan_tilt,
        "pan_cfg": pan_cfg,
        "pivot_offset": pivot_offset,
        "pan_zero": pan_zero,
        "tilt_zero": tilt_zero,
        "laser_master": True,
        "display": display,
    }

    print("[INFO] Serial hardware: %s" % ("connected" if using_serial else "DISABLED"))
    print("[INFO] Keys: 1=Biru 2=Kuning 3=Pink  C=Clear  L=Laser on/off  Q=Quit")

    fps = 0.0
    last = time.time()
    running = True
    processed = 0
    try:
        while running:
            frame, info, record = process_frame(None, state)
            now = time.time()
            dt = now - last
            last = now
            if dt > 0:
                fps = 0.9 * fps + 0.1 * (1.0 / dt)
            info["fps"] = "%.1f" % fps

            if frame is not None:
                processed += 1

            if record is not None and logger is not None:
                logger.log(record)

            if frame is not None and not args.no_display:
                display.draw_status(frame, info)
                display.show(frame)
                key = display.wait_key(1)
                if key in (ord('q'), 27):
                    running = False
                elif key in (ord('1'), ord('2'), ord('3')):
                    selector.select(chr(key))
                elif key in (ord('c'), ord('C')):
                    selector.clear()
                elif key in (ord('l'), ord('L')):
                    state["laser_master"] = not state["laser_master"]
                    if not state["laser_master"]:
                        pan_tilt.set_laser(False)
            elif args.no_display:
                time.sleep(0.01)

            if args.max_frames and processed >= args.max_frames:
                running = False
    except KeyboardInterrupt:
        print("\n[INFO] Interrupted by user.")
    finally:
        try:
            pan_tilt.stop()  # SAFE: hold position + laser OFF
        except Exception:  # noqa: BLE001
            pass
        pan_tilt.close()
        camera.release()
        if logger is not None:
            logger.close()
        if not args.no_display:
            display.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
