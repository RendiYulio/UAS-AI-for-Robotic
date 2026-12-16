"""CSV logger used to collect measurement data for the UAS report."""

import csv
import os
import time


class CSVLogger(object):
    FIELDS = [
        "timestamp", "target", "key", "center_x", "center_y", "bbox_w",
        "bbox_h", "disparity", "depth_cm", "x_cm", "y_cm", "z_cm",
        "pan_deg", "tilt_deg", "spot_x", "spot_y", "spot_error_px", "laser",
        "status",
    ]

    def __init__(self, path):
        self.path = path
        directory = os.path.dirname(path)
        if directory and not os.path.isdir(directory):
            os.makedirs(directory)
        self._file = open(path, "w", newline="")
        self._writer = csv.DictWriter(self._file, fieldnames=self.FIELDS)
        self._writer.writeheader()

    def log(self, record):
        row = {field: "" for field in self.FIELDS}
        row["timestamp"] = time.strftime("%Y-%m-%d %H:%M:%S")
        for key, value in record.items():
            if key in row:
                row[key] = value
        self._writer.writerow(row)
        self._file.flush()

    def close(self):
        if self._file is not None:
            self._file.close()
            self._file = None
