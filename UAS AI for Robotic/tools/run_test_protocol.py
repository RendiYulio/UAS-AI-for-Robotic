"""Interactive measurement protocol for the UAS report.

Walks through the required test grid (targets x distances x horizontal
positions x heights x 5 trials) and records ground-truth measurements to CSV.

Usage::

    python tools/run_test_protocol.py --out data/test_results/manual_test.csv
"""

import argparse
import csv
import os
import sys

DISTANCES = [30, 60, 100]
HORIZONTAL = ["kiri", "tengah", "kanan"]
HEIGHTS = ["rendah", "tinggi"]
TARGETS = ["Biru", "Kuning", "Pink"]
TRIALS = 5

FIELDS = [
    "target", "distance_actual_cm", "distance_est_cm", "horizontal",
    "height", "trial", "pointing_error_cm", "response_time_s", "success",
]


def prompt(label, default=""):
    value = input("%s [%s]: " % (label, default)).strip()
    return value if value else default


def main(argv=None):
    parser = argparse.ArgumentParser(description="Guided measurement protocol")
    parser.add_argument("--out", default="data/test_results/manual_test.csv")
    parser.add_argument("--method", default="stereo", choices=["stereo", "monocular"])
    args = parser.parse_args(argv)

    directory = os.path.dirname(args.out)
    if directory and not os.path.isdir(directory):
        os.makedirs(directory)

    exists = os.path.exists(args.out)
    handle = open(args.out, "a", newline="")
    writer = csv.DictWriter(handle, fieldnames=FIELDS)
    if not exists:
        writer.writeheader()

    print("[INFO] Method: %s. Leave blank to accept defaults, 's' to skip a trial."
          % args.method)
    try:
        for target in TARGETS:
            for distance in DISTANCES:
                for horizontal in HORIZONTAL:
                    for height in HEIGHTS:
                        for trial in range(1, TRIALS + 1):
                            print("\n--- %s | %d cm | %s | %s | trial %d ---"
                                  % (target, distance, horizontal, height, trial))
                            est = prompt("estimated distance (cm)")
                            if est.lower() == "s":
                                continue
                            error = prompt("pointing error (cm)")
                            if error.lower() == "s":
                                continue
                            response = prompt("response time (s)", "0")
                            success = prompt("success (1/0)", "1")
                            writer.writerow({
                                "target": target,
                                "distance_actual_cm": distance,
                                "distance_est_cm": est,
                                "horizontal": horizontal,
                                "height": height,
                                "trial": trial,
                                "pointing_error_cm": error,
                                "response_time_s": response,
                                "success": success,
                            })
                            handle.flush()
    except KeyboardInterrupt:
        print("\n[INFO] Stopped, partial data saved.")
    finally:
        handle.close()
    print("[INFO] Saved to %s" % args.out)


if __name__ == "__main__":
    main()
