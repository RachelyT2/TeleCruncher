"""
gpu_metrics_analysis.py

Purpose:
- Consume a pandas DataFrame (or CSV) with at least:
    timestamp + a chosen metric column (default: gpu_utilization).
- Resample by a time window (e.g., "1min") and apply an aggregation (mean/max/min).
- Plot a Matplotlib time-series: X = time, Y = aggregated value.

Expected DataFrame schema (default metric: GPU Utilization):
- required columns:
    - timestamp : datetime-like (preferably tz-aware / UTC)
    - gpu_utilization : float in [0, 100], units: %
- optional columns for filtering/debugging:
    device_id, gpu_index, seq_no, scope, block_id, thread_id

Typical usage:
1) df = load_from_csv("analysis/out/telemetry_util_24h.csv")
2) aggregate_and_plot(df, metric_col="gpu_utilization", agg="mean", freq="1min",
                      title="GPU Utilization (Mean per Minute - 24h)")
"""

from __future__ import annotations
import pandas as pd
import matplotlib.pyplot as plt
from typing import Callable, Union, Optional

AggType = Union[str, Callable]  # "mean" | "max" | "min" | callable

PLOT = False  # turn on temporarily if you want a quick look


def validate_util_df(df: pd.DataFrame) -> pd.DataFrame:
    """
    Basic validator for a utilization DataFrame.
    Ensures required columns exist and are properly typed.
    """
    required = ["timestamp", "gpu_utilization"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    out = df.copy()

    # Ensure timestamp is datetime (tz-aware if possible, UTC recommended).
    out["timestamp"] = pd.to_datetime(out["timestamp"], utc=True, errors="raise")

    # Force numeric metric and check for NaNs
    out["gpu_utilization"] = pd.to_numeric(out["gpu_utilization"], errors="coerce")
    if out["gpu_utilization"].isna().any():
        raise ValueError("gpu_utilization contains non-numeric values")

    # Optional range warning (not fatal)
    bad = ~out["gpu_utilization"].between(0, 100)
    if bad.any():
        print(f"Warning: {bad.sum()} rows outside 0–100% range")

    return out.sort_values("timestamp")


def aggregate_and_plot(
    df: pd.DataFrame,
    metric_col: str = "gpu_utilization",
    agg: AggType = "mean",        # "mean" | "max" | "min" | callable
    freq: str = "1min",           # resample frequency, e.g., "30s", "1min", "5min"
    title: str = "GPU Metric (Aggregated)",
    tz: Optional[str] = None,     # e.g., "Asia/Jerusalem"
    output_png: Optional[str] = None,
) -> pd.DataFrame:
    """
    - Converts 'timestamp' to datetime, sets it as the index.
    - Resamples by 'freq' and applies the given aggregation.
    - Plots a line chart with Matplotlib.
    - Returns the aggregated DataFrame (index = resampled timestamps).

    Note:
    - If tz is provided, the index is converted for display; underlying math is the same.
    """
    if "timestamp" not in df.columns:
        raise ValueError("DataFrame must contain 'timestamp' column.")
    if metric_col not in df.columns:
        raise ValueError(f"DataFrame must contain the metric column '{metric_col}'.")

    out = df.copy()

    # Ensure timestamp index
    out["timestamp"] = pd.to_datetime(out["timestamp"], utc=True, errors="coerce")
    out = out.dropna(subset=["timestamp"]).set_index("timestamp").sort_index()

    # Optional: convert timezone (for plotting labels)
    if tz:
        try:
            out = out.tz_convert(tz)
        except Exception:
            # If the index is naive, localize to UTC first and then convert.
            out = out.tz_localize("UTC").tz_convert(tz)

    # Keep only the metric column as numeric
    out = out[[metric_col]].apply(pd.to_numeric, errors="coerce").dropna()

    # Resample + aggregate
    if isinstance(agg, str):
        agg_df = out.resample(freq).agg({metric_col: agg})
    else:
        # Custom callable aggregation
        agg_df = out.resample(freq).apply({metric_col: agg})

    # Plot
    plt.figure(figsize=(10, 5))
    plt.plot(agg_df.index, agg_df[metric_col])
    plt.xlabel("Time")
    plt.ylabel(metric_col.replace("_", " ").title())
    plt.title(title)
    plt.tight_layout()

    if output_png:
        plt.savefig(output_png, dpi=150)
    plt.show()

    return agg_df


def load_from_csv(path: str = "analysis/out/telemetry_util_24h.csv") -> pd.DataFrame:
    """
    Load a CSV into a DataFrame and parse timestamp.
    Default path points to the simulator's CSV output.
    """
    df = pd.read_csv(path)
    # We don't enforce a fixed metric column name here
    # but for "utilization" workflows we expect 'gpu_utilization'.
    return df


if __name__ == "__main__":
    # Example run:
    # 1) Load CSV produced by the simulator (or any CSV with expected schema).
    df = load_from_csv("analysis/out/telemetry_util_24h.csv")

    # 2) (Optional) Validate schema for utilization-specific flows.
    # Comment this out if you're plotting other metrics with different column names.
    if "gpu_utilization" in df.columns:
        df = validate_util_df(df)

    # 3) Aggregate and plot (mean per minute)
    aggregated = aggregate_and_plot(
        df=df,
        metric_col="gpu_utilization",
        agg="mean",
        freq="1min",
        title="GPU Utilization (Mean per Minute - 24h)",
        # tz="Asia/Jerusalem",
        # output_png="analysis/out/gpu_util_mean_per_min.png",
    )
    print("\nAggregated head():")
    print(aggregated.head())


if PLOT:
    s = df.set_index("timestamp")["gpu_utilization"].resample("1min").max()
    plt.figure(figsize=(11, 4.5))
    plt.plot(s.index, s.values, linewidth=2.0)
    plt.title("GPU Utilization — Max per Minute (Varied Pattern)")
    plt.xlabel("Time"); plt.ylabel("Utilization (%)")
    plt.tight_layout()
    plt.show()