"""Analyse measurement CSVs: depth error, pointing error, success rate.

Usage::

    python tools/analyze_results.py --input data/test_results/manual_test.csv \
        --out data/test_results/analysis

Optionally compare stereo vs monocular by passing two files::

    python tools/analyze_results.py --compare data/test_results/stereo.csv \
        data/test_results/mono.csv
"""

import argparse
import math
import os

os.environ.setdefault("OPENBLAS_CORETYPE", "ARMV8")

import numpy as np
import pandas as pd


def _to_float(series):
    return pd.to_numeric(series, errors="coerce")


def summarize(df):
    df = df.copy()
    df["distance_est_cm"] = _to_float(df["distance_est_cm"])
    df["distance_actual_cm"] = _to_float(df["distance_actual_cm"])
    df["pointing_error_cm"] = _to_float(df["pointing_error_cm"])
    df["response_time_s"] = _to_float(df["response_time_s"])
    df["success"] = _to_float(df["success"])
    df["abs_depth_error"] = (df["distance_est_cm"] - df["distance_actual_cm"]).abs()

    grouped = df.groupby("target").agg(
        mean_abs_depth_error=("abs_depth_error", "mean"),
        rmse_depth=("abs_depth_error", lambda s: math.sqrt(np.nanmean(np.square(s)))),
        mean_pointing_error=("pointing_error_cm", "mean"),
        success_rate=("success", lambda s: 100.0 * np.nanmean(s)),
        mean_response_s=("response_time_s", "mean"),
        trials=("success", "count"),
    )
    return grouped.reset_index()


def print_table(title, df):
    print("\n=== %s ===" % title)
    with pd.option_context("display.max_columns", None, "display.width", 160):
        print(df.to_string(index=False))


def plot(df, out_prefix):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("[WARN] matplotlib not available, skipping plots")
        return
    summary = summarize(df)
    fig, axes = plt.subplots(1, 3, figsize=(15, 4))
    axes[0].bar(summary["target"], summary["mean_abs_depth_error"])
    axes[0].set_title("Mean abs depth error (cm)")
    axes[1].bar(summary["target"], summary["mean_pointing_error"])
    axes[1].set_title("Mean pointing error (cm)")
    axes[2].bar(summary["target"], summary["success_rate"])
    axes[2].set_title("Success rate (%)")
    axes[2].set_ylim(0, 100)
    fig.tight_layout()
    fig.savefig(out_prefix + "_summary.png", dpi=120)
    print("[INFO] Saved %s_summary.png" % out_prefix)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Analyse measurement data")
    parser.add_argument("--input", nargs="+", default=["data/test_results/manual_test.csv"],
                        help="One or more CSV files")
    parser.add_argument("--out", default="data/test_results/analysis")
    parser.add_argument("--compare", nargs=2, metavar=("STEREO", "MONO"))
    args = parser.parse_args(argv)

    directory = os.path.dirname(args.out)
    if directory and not os.path.isdir(directory):
        os.makedirs(directory)

    if args.compare:
        stereo = summarize(pd.read_csv(args.compare[0]))
        mono = summarize(pd.read_csv(args.compare[1]))
        print_table("STEREO", stereo)
        print_table("MONOCULAR", mono)
        stereo.to_csv(args.out + "_stereo.csv", index=False)
        mono.to_csv(args.out + "_mono.csv", index=False)
        return

    frames = [pd.read_csv(path) for path in args.input if os.path.exists(path)]
    if not frames:
        raise SystemExit("No input CSV found")
    df = pd.concat(frames, ignore_index=True)
    summary = summarize(df)
    print_table("SUMMARY", summary)
    summary.to_csv(args.out + "_summary.csv", index=False)
    plot(df, args.out)


if __name__ == "__main__":
    main()
