"""On-screen overlay dashboard for the target pointer."""

import cv2


def _put(img, text, org, color=(255, 255, 255), scale=0.55, thickness=1):
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0),
                thickness + 2, cv2.LINE_AA)
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, color,
                thickness, cv2.LINE_AA)


class Display(object):
    def __init__(self, window_name="UAS AI for Robotics - Target Pointer"):
        self.window_name = window_name

    def draw_detections(self, frame, detections, selected_key=None,
                        laser_spot=None):
        for det in detections:
            x, y, w, h = det["bbox"]
            is_selected = (det["key"] == selected_key)
            color = det["color"]
            thickness = 3 if is_selected else 1
            cv2.rectangle(frame, (x, y), (x + w, y + h), color, thickness)
            cx, cy = [int(v) for v in det["centroid"]]
            cv2.circle(frame, (cx, cy), 3, color, -1)
            label = "%s [%s]%s" % (
                det["name"], det["key"], "  <-- SELECTED" if is_selected else ""
            )
            _put(frame, label, (x, max(15, y - 8)), color)
        if laser_spot is not None:
            lx, ly = [int(v) for v in laser_spot["centroid"]]
            cv2.drawMarker(frame, (lx, ly), (0, 0, 255),
                           cv2.MARKER_CROSS, 16, 2)
        return frame

    def draw_status(self, frame, info):
        lines = [
            "Status   : %s" % info.get("status", "-"),
            "Target   : %s" % info.get("target", "-"),
            "Distance : %s" % info.get("distance", "-"),
            "Point3D  : %s" % info.get("point3d", "-"),
            "Pan/Tilt : %s" % info.get("angles", "-"),
            "Laser    : %s" % info.get("laser", "N/A"),
            "FPS      : %s" % info.get("fps", "-"),
            "Keys     : 1=Biru 2=Kuning 3=Pink C=Clear L=Laser Q=Quit",
        ]
        y = 20
        for line in lines:
            _put(frame, line, (10, y), (0, 255, 255), 0.55, 1)
            y += 22
        return frame

    def show(self, frame):
        cv2.imshow(self.window_name, frame)

    @staticmethod
    def wait_key(delay=1):
        return cv2.waitKey(delay) & 0xFF

    def close(self):
        cv2.destroyAllWindows()
