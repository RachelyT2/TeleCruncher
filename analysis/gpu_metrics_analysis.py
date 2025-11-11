# """
# gpu_metrics_analysis.py

# Purpose:
# - Consume a pandas DataFrame (or CSV) with at least:
#     timestamp +    # ...existing code...
    
#     def main():
#         # ...existing code...
#         data = generate_utilization_day(
#             device_id="GPU00001",
#             gpu_index=0,
#             seconds=1_000_000,  # <-- כאן משנים למיליון
#             seed=42,
#             pattern="varied"
#         )
#         # ...existing code...
    
#     if __name__ == "__main__":
#         main()
#     # ...existing code... a chosen metric column (default: gpu_utilization).
# - Resample by a time window (e.g., "1min") and apply an aggregation (mean/max/min).
# - Plot a Matplotlib time-series: X = time, Y = aggregated value.

# Expected DataFrame schema (default metric: GPU Utilization):
# - required columns:
#     - timestamp : datetime-like (preferably tz-aware / UTC)
#     - gpu_utilization : float in [0, 100], units: %
# - optional columns for filtering/debugging:
#     device_id, gpu_index, seq_no, scope, block_id, thread_id

# Typical usage:
# 1) df = load_from_csv("analysis/out/telemetry_util_24h.csv")
# 2) aggregate_and_plot(df, metric_col="gpu_utilization", agg="mean", freq="1min",
#                       title="GPU Utilization (Mean per Minute - 24h)")
# """

# from __future__ import annotations
# import pandas as pd
# import matplotlib.pyplot as plt
# from typing import Callable, Union, Optional

# AggType = Union[str, Callable]  # "mean" | "max" | "min" | callable

# PLOT = False  # turn on temporarily if you want a quick look


# def validate_util_df(df: pd.DataFrame) -> pd.DataFrame:
#     """
#     Basic validator for a utilization DataFrame.
#     Ensures required columns exist and are properly typed.
#     """
#     required = ["timestamp", "gpu_utilization"]
#     missing = [c for c in required if c not in df.columns]
#     if missing:
#         raise ValueError(f"Missing required columns: {missing}")

#     out = df.copy()

#     # Ensure timestamp is datetime (tz-aware if possible, UTC recommended).
#     out["timestamp"] = pd.to_datetime(out["timestamp"], utc=True, errors="raise")

#     # Force numeric metric and check for NaNs
#     out["gpu_utilization"] = pd.to_numeric(out["gpu_utilization"], errors="coerce")
#     if out["gpu_utilization"].isna().any():
#         raise ValueError("gpu_utilization contains non-numeric values")

#     # Optional range warning (not fatal)
#     bad = ~out["gpu_utilization"].between(0, 100)
#     if bad.any():
#         print(f"Warning: {bad.sum()} rows outside 0–100% range")

#     return out.sort_values("timestamp")


# def aggregate_and_plot(
#     df: pd.DataFrame,
#     metric_col: str = "gpu_utilization",
#     agg: AggType = "mean",        # "mean" | "max" | "min" | callable
#     freq: str = "1min",           # resample frequency, e.g., "30s", "1min", "5min"
#     title: str = "GPU Metric (Aggregated)",
#     tz: Optional[str] = None,     # e.g., "Asia/Jerusalem"
#     output_png: Optional[str] = None,
# ) -> pd.DataFrame:
#     """
#     - Converts 'timestamp' to datetime, sets it as the index.
#     - Resamples by 'freq' and applies the given aggregation.
#     - Plots a line chart with Matplotlib.
#     - Returns the aggregated DataFrame (index = resampled timestamps).

#     Note:
#     - If tz is provided, the index is converted for display; underlying math is the same.
#     """
#     if "timestamp" not in df.columns:
#         raise ValueError("DataFrame must contain 'timestamp' column.")
#     if metric_col not in df.columns:
#         raise ValueError(f"DataFrame must contain the metric column '{metric_col}'.")

#     out = df.copy()

#     # Ensure timestamp index
#     out["timestamp"] = pd.to_datetime(out["timestamp"], utc=True, errors="coerce")
#     out = out.dropna(subset=["timestamp"]).set_index("timestamp").sort_index()

#     # Optional: convert timezone (for plotting labels)
#     if tz:
#         try:
#             out = out.tz_convert(tz)
#         except Exception:
#             # If the index is naive, localize to UTC first and then convert.
#             out = out.tz_localize("UTC").tz_convert(tz)

#     # Keep only the metric column as numeric
#     out = out[[metric_col]].apply(pd.to_numeric, errors="coerce").dropna()

#     # Resample + aggregate
#     if isinstance(agg, str):
#         agg_df = out.resample(freq).agg({metric_col: agg})
#     else:
#         # Custom callable aggregation
#         agg_df = out.resample(freq).apply({metric_col: agg})

#     # Plot
#     plt.figure(figsize=(10, 5))
#     plt.plot(agg_df.index, agg_df[metric_col])
#     plt.xlabel("Time")
#     plt.ylabel(metric_col.replace("_", " ").title())
#     plt.title(title)
#     plt.tight_layout()

#     if output_png:
#         plt.savefig(output_png, dpi=150)
#     plt.show()

#     return agg_df


# def load_from_csv(path: str = "analysis/out/telemetry_util_24h.csv") -> pd.DataFrame:
#     """
#     Load a CSV into a DataFrame and parse timestamp.
#     Default path points to the simulator's CSV output.
#     """
#     df = pd.read_csv(path)
#     # We don't enforce a fixed metric column name here
#     # but for "utilization" workflows we expect 'gpu_utilization'.
#     return df


# if __name__ == "__main__":
#     # Example run:
#     # 1) Load CSV produced by the simulator (or any CSV with expected schema).
#     df = load_from_csv("analysis/out/telemetry_util_24h.csv")

#     # 2) (Optional) Validate schema for utilization-specific flows.
#     # Comment this out if you're plotting other metrics with different column names.
#     if "gpu_utilization" in df.columns:
#         df = validate_util_df(df)

#     # 3) Aggregate and plot (mean per minute)
#     aggregated = aggregate_and_plot(
#         df=df,
#         metric_col="gpu_utilization",
#         agg="mean",
#         freq="1min",
#         title="GPU Utilization (Mean per Minute - 24h)",
#         # tz="Asia/Jerusalem",
#         # output_png="analysis/out/gpu_util_mean_per_min.png",
#     )
#     print("\nAggregated head():")
#     print(aggregated.head())


# if PLOT:
#     s = df.set_index("timestamp")["gpu_utilization"].resample("1min").max()
#     plt.figure(figsize=(11, 4.5))
#     plt.plot(s.index, s.values, linewidth=2.0)
#     plt.title("GPU Utilization — Max per Minute (Varied Pattern)")
#     plt.xlabel("Time"); plt.ylabel("Utilization (%)")
#     plt.tight_layout()
#     plt.show()


# read_bin_graph.py
# קורא קובץ BIN ומציג את הנתונים בגרף

# read_bin_chunks_graph.py
# קריאה מקובץ BIN בחתיכות קטנות והצגה בגרף בצורה יעילה

# read_bin_fast_plot.py
from pathlib import Path
import os
import numpy as np
import matplotlib.pyplot as plt

def simple_sample_plot(path: Path, points: int = 2000):
    """דוגמאי פשוט: בוחר ~points נקודות אחידות מהקובץ ומצייר אותן."""
    size = path.stat().st_size
    if size == 0:
        print("Empty file")
        return
    n = min(points, size)
    mem = np.memmap(path, dtype=np.uint8, mode='r')
    indices = np.linspace(0, size - 1, num=n, dtype=np.int64)
    data = mem[indices]
    plt.figure(figsize=(11,4))
    plt.plot(data, linewidth=0.6, alpha=0.85)       # ללא סמנים, קו דק
    plt.title(f"Sampled ({len(data)} points) — {path.name}")
    plt.xlabel("sample index"); plt.ylabel("byte value (0-255)")
    plt.grid(True); plt.tight_layout(); plt.show()


def overview_minmax_plot(path: Path, bins: int = 2000):
    """
    טוב לתצוגה מקיפה של קובץ גדול:
    - מחלק את הקובץ ל־bins שווים (או כמעט)
    - מחשב min/max/mean בכל bin
    - מצייר שטח בין min ו-max + קו ה־mean
    """
    size = path.stat().st_size
    if size == 0:
        print("Empty file")
        return

    n_bins = min(bins, size)
    bin_size = (size + n_bins - 1) // n_bins

    mem = np.memmap(path, dtype=np.uint8, mode='r')
    mins = np.empty(n_bins, dtype=np.float32)
    maxs = np.empty(n_bins, dtype=np.float32)
    means = np.empty(n_bins, dtype=np.float32)

    for i in range(n_bins):
        s = i * bin_size
        e = min(size, s + bin_size)
        block = mem[s:e]
        if block.size == 0:
            mins[i] = np.nan; maxs[i] = np.nan; means[i] = np.nan
        else:
            mins[i] = float(block.min())
            maxs[i] = float(block.max())
            means[i] = float(block.mean())

    x = np.arange(n_bins)
    plt.figure(figsize=(12,4))
    plt.fill_between(x, mins, maxs, alpha=0.25, rasterized=True, label="min..max")
    plt.plot(x, means, linewidth=1.0, rasterized=True, label="mean")
    plt.title(f"Overview (bins={n_bins}) — {path.name} — {size} bytes")
    plt.xlabel("bin"); plt.ylabel("value (0-255)")
    plt.legend(loc="upper right"); plt.grid(True); plt.tight_layout(); plt.show()


def histogram_plot(path: Path, max_bytes: int = None):
    """הצגת התפלגות ערכי הבייט (מהיר מאוד). אפשר להגביל לקריאת N הבייט הראשונים."""
    size = path.stat().st_size
    to_read = size if max_bytes is None else min(size, max_bytes)
    mem = np.memmap(path, dtype=np.uint8, mode='r')[:to_read]
    plt.figure(figsize=(10,4))
    plt.hist(mem, bins=256)
    plt.title(f"Histogram ({to_read} bytes) — {path.name}")
    plt.xlabel("byte value (0-255)"); plt.ylabel("frequency")
    plt.tight_layout(); plt.show()


if __name__ == "__main__":
    # שנו כאן את הנתיב לקובץ ה-BIN שלכם
    FILE = Path("analysis/out/telemetry.bin")

    # אופציות מומלצות — בחרו אחת:
    # 1) דגימה פשוטה (מהירה) — good for quick look
    simple_sample_plot(FILE, points=2000)

    # 2) תצוגה מקיפה עם min/max/mean לכל bin — תוצאה מידעית ויעילה
    # overview_minmax_plot(FILE, bins=2000)

    # 3) היסטוגרמה של הערכים (להבין את התפלגות הבייטים)
    # histogram_plot(FILE, max_bytes=10_000_000)
