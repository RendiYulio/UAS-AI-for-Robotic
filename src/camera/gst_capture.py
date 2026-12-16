"""GStreamer/Argus capture backend for Jetson CSI cameras.

The pip/system OpenCV builds on this Jetson do **not** include GStreamer, so
``cv2.VideoCapture`` cannot use ``nvarguscamerasrc``. This backend pulls frames
directly from a GStreamer ``appsink`` using Python-GI and exposes a tiny
``read()`` / ``release()`` interface compatible with ``StereoCamera``.

Requires the system packages ``python3-gi`` and ``gstreamer1.0-*`` (present on
JetPack).
"""

import os
import threading

os.environ.setdefault("OPENBLAS_CORETYPE", "ARMV8")

import numpy as np

try:
    import gi
    gi.require_version("Gst", "1.0")
    from gi.repository import Gst
    GST_AVAILABLE = True
except (ImportError, ValueError):
    Gst = None
    GST_AVAILABLE = False


class GstCapture(object):
    def __init__(self, sensor_id=0, width=1280, height=720, fps=30,
                 out_width=None, out_height=None, flip_method=0, logger=None):
        self.sensor_id = sensor_id
        self.width = width
        self.height = height
        self.fps = fps
        self.out_width = out_width or width
        self.out_height = out_height or height
        self.flip_method = flip_method
        self.logger = logger
        self._pipeline = None
        self._sink = None
        self._frame = None
        self._lock = threading.Lock()
        self._running = False
        self._thread = None

    def pipeline_string(self):
        return (
            "nvarguscamerasrc sensor-id=%d ! "
            "video/x-raw(memory:NVMM),width=%d,height=%d,framerate=%d/1 ! "
            "nvvidconv flip-method=%d ! "
            "video/x-raw,width=%d,height=%d,format=BGRx ! videoconvert ! "
            "video/x-raw,format=BGR ! "
            "appsink name=sink emit-signals=false max-buffers=1 drop=true sync=false"
            % (self.sensor_id, self.width, self.height, self.fps,
               self.flip_method, self.out_width, self.out_height)
        )

    def open(self):
        if not GST_AVAILABLE:
            raise RuntimeError("Python-GI / GStreamer not available")
        Gst.init(None)
        self._pipeline = Gst.parse_launch(self.pipeline_string())
        self._sink = self._pipeline.get_by_name("sink")
        self._pipeline.set_state(Gst.State.PLAYING)
        self._running = True
        self._thread = threading.Thread(target=self._loop)
        self._thread.daemon = True
        self._thread.start()
        return self

    def _loop(self):
        while self._running:
            sample = self._sink.emit("pull-sample")
            if sample is None:
                continue
            buf = sample.get_buffer()
            caps = sample.get_caps()
            structure = caps.get_structure(0)
            width = structure.get_value("width")
            height = structure.get_value("height")
            ok, mapinfo = buf.map(Gst.MapFlags.READ)
            if not ok:
                continue
            try:
                frame = np.frombuffer(mapinfo.data, dtype=np.uint8)
                frame = frame.reshape((height, width, 3)).copy()
            finally:
                buf.unmap(mapinfo)
            with self._lock:
                self._frame = frame

    def is_open(self):
        return self._pipeline is not None

    def read(self):
        with self._lock:
            if self._frame is None:
                return None
            return self._frame.copy()

    def release(self):
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=1.0)
        if self._pipeline is not None:
            self._pipeline.set_state(Gst.State.NULL)
            self._pipeline = None
