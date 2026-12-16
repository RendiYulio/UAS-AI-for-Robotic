"""Colour target detection (Biru / Kuning / Pink) and laser spot detection."""

import numpy as np
import cv2


def _ranges(cfg):
    lower = np.array(cfg.get("hsv_lower", [0, 0, 0]), dtype=np.uint8)
    upper = np.array(cfg.get("hsv_upper", [179, 255, 255]), dtype=np.uint8)
    return lower, upper


class TargetDetector(object):
    def __init__(self, target_config, logger=None):
        self.logger = logger
        self.targets = []
        targets_cfg = target_config.get("targets", {})
        order = []
        for key, cfg in targets_cfg.items():
            lower, upper = _ranges(cfg)
            item = {
                "key": str(cfg.get("key", key)),
                "name": cfg.get("name", key),
                "slug": key,
                "lower": lower,
                "upper": upper,
                "min_area": int(cfg.get("min_area", 300)),
                "color": tuple(int(c) for c in cfg.get("display_color", [0, 255, 0])),
            }
            self.targets.append(item)
            order.append(str(cfg.get("key", key)))
        self.order = order

        laser_cfg = target_config.get("laser_spot", {}) or {}
        self.laser_lower1 = np.array(laser_cfg.get("hsv_lower1", [0, 100, 200]), np.uint8)
        self.laser_upper1 = np.array(laser_cfg.get("hsv_upper1", [10, 255, 255]), np.uint8)
        self.laser_lower2 = np.array(laser_cfg.get("hsv_lower2", [165, 100, 200]), np.uint8)
        self.laser_upper2 = np.array(laser_cfg.get("hsv_upper2", [179, 255, 255]), np.uint8)
        self.laser_min_area = int(laser_cfg.get("min_area", 5))
        self.laser_max_area = int(laser_cfg.get("max_area", 250))

    # -------------------------------------------------------------- targets
    def detect(self, image):
        if image is None:
            return []
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        kernel = np.ones((5, 5), np.uint8)
        detections = []
        for target in self.targets:
            mask = cv2.inRange(hsv, target["lower"], target["upper"])
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
            mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
            contours, _ = cv2.findContours(
                mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            if not contours:
                continue
            contour = max(contours, key=cv2.contourArea)
            area = float(cv2.contourArea(contour))
            if area < target["min_area"]:
                continue
            x, y, w, h = cv2.boundingRect(contour)
            moments = cv2.moments(contour)
            if moments["m00"] == 0:
                cx = x + w / 2.0
                cy = y + h / 2.0
            else:
                cx = moments["m10"] / moments["m00"]
                cy = moments["m01"] / moments["m00"]
            detections.append({
                "key": target["key"],
                "name": target["name"],
                "slug": target["slug"],
                "color": target["color"],
                "centroid": (float(cx), float(cy)),
                "bbox": (int(x), int(y), int(w), int(h)),
                "area": area,
                "contour": contour,
                "mask": mask,
            })
        return detections

    # ----------------------------------------------------------- laser spot
    def detect_laser_spot(self, image):
        if image is None:
            return None
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, self.laser_lower1, self.laser_upper1)
        mask |= cv2.inRange(hsv, self.laser_lower2, self.laser_upper2)
        contours, _ = cv2.findContours(
            mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        best = None
        best_area = 0.0
        for contour in contours:
            area = float(cv2.contourArea(contour))
            if area < self.laser_min_area or area > self.laser_max_area:
                continue
            if area > best_area:
                best_area = area
                best = contour
        if best is None:
            return None
        moments = cv2.moments(best)
        if moments["m00"] == 0:
            x, y, w, h = cv2.boundingRect(best)
            cx, cy = x + w / 2.0, y + h / 2.0
        else:
            cx = moments["m10"] / moments["m00"]
            cy = moments["m01"] / moments["m00"]
        return {
            "centroid": (float(cx), float(cy)),
            "bbox": cv2.boundingRect(best),
            "area": best_area,
        }
