"""Target selection and tracking.

Detections for all colours are produced every frame. The selector decides
which one the user is interested in (keyboard ``1``/``2``/``3``) and keeps a
stable lock using nearest-neighbour tracking plus hysteresis.
"""

import math


def _distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


class TargetSelector(object):
    def __init__(self, order=None, max_jump_px=120.0):
        self.order = order or ["1", "2", "3"]
        self.selected_key = None
        self.last_centroid = None
        self.max_jump_px = max_jump_px

    def select(self, key):
        key = str(key)
        if key in self.order:
            if key != self.selected_key:
                self.last_centroid = None
            self.selected_key = key
            return True
        return False

    def clear(self):
        self.selected_key = None
        self.last_centroid = None

    def choose(self, detections):
        """Return the locked detection for the selected colour, or None."""
        if not detections:
            return None
        if self.selected_key is None:
            chosen = max(detections, key=lambda d: d["area"])
            self.selected_key = chosen["key"]
            self.last_centroid = chosen["centroid"]
            return chosen
        candidates = [d for d in detections if d["key"] == self.selected_key]
        if not candidates:
            chosen = max(detections, key=lambda d: d["area"])
            self.selected_key = chosen["key"]
            self.last_centroid = chosen["centroid"]
            return chosen
        if len(candidates) == 1:
            chosen = candidates[0]
        elif self.last_centroid is not None:
            chosen = min(
                candidates,
                key=lambda d: _distance(d["centroid"], self.last_centroid),
            )
            if _distance(chosen["centroid"], self.last_centroid) > self.max_jump_px:
                chosen = max(candidates, key=lambda d: d["area"])
        else:
            chosen = max(candidates, key=lambda d: d["area"])
        self.last_centroid = chosen["centroid"]
        return chosen
