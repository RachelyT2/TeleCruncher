import os
import sys
import logging
import pandas as pd
import polars as pl
from pprint import pprint
from datetime import datetime

# --- PATH SETUP ---
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)

# --- IMPORTS ---
from src.visualization.aggregations.db_queries_aggregation import DBQueriesAggregation
# from src.visualization.aggregations.polars_aggregation import PolarsAggregations
from src.utils.decorators import measure_performance_streaming
from src.io.influx_reader import InfluxReader

from src.utils.logging_config import setup_logging

# --- LOGGING ---
logger = setup_logging(
    level=logging.INFO,
    enable_influx=False,
    enable_sqlite=True,
    source="benchmark"
)

# === function to fetch raw data ===
@measure_performance_streaming
def fetch_raw_data(influx, interval="15 minutes"):
    query = f"""
    SELECT * FROM gpu_mig_telemetry_v1
    """
    df = influx.query(query)
    return df

# === function to preprocess raw data ===
@measure_performance_streaming
def preprocess_raw_data(df_raw):
    df_raw['value_numeric'] = df_raw['value_bits'].apply(convert_value_bits)
    df_raw['gpu_index'] = pd.to_numeric(df_raw.get('gpu_index', None), errors='coerce')
    df_raw['gpu_i_profile'] = df_raw.get('gpu_i_profile', '').astype(str)
    df_raw['gpu_i_id'] = df_raw.get('gpu_i_id', '').astype(str)
    df_raw['instance_key'] = df_raw['gpu_i_profile'] + "_id_" + df_raw['gpu_i_id']

    # Convert to Polars
    df_pl = pl.from_pandas(df_raw)
    if 'time' in df_pl.columns:
        df_pl = df_pl.with_columns([
            pl.col('time').cast(pl.Datetime('ns'))
        ])
    df_pl = df_pl.rechunk()
    df_pl = df_pl.clone()
    return df_pl

def convert_value_bits(val):
    if pd.isna(val):
        return None
    if val is True or str(val).lower() == 'true':
        return 1.0
    if val is False or str(val).lower() == 'false':
        return 0.0
    try:
        if isinstance(val, (bytes, bytearray)):
            return float(int.from_bytes(val, byteorder='little', signed=False))
    except Exception:
        pass
    try:
        s = str(val)
        if s.startswith(('0x', '0X')):
            return float(int(s, 16))
    except Exception:
        pass
    try:
        return float(val)
    except Exception:
        return None

# === function to run all aggregations ===
def run_all_aggregations(agg_obj, df_local=None, source="DB", n_runs=3, is_polars=False):
    metrics_list = []
    funcs = [
        ("compute_tab1_agg", {"metric": "GPU_UTILIZATION", "gpu": 0, "profile": None, "time_bucket": "5s"}),
        ("compute_tab2_efficiency", {"selected_gpu": 0}),
        ("compute_tab3_wide", {"selected_gpu": 0, "time_bucket": "1s"}),
        ("compute_tab5_wide", {"gpu_index": 0, "time_bucket": "1s"}),
        ("compute_tab6_heatmap", {"metric": "GPU_UTILIZATION"}),
        ("compute_tab7_radar", {"selected_gpu": 0}),
        ("compute_tab8_box", {"metric": "GPU_UTILIZATION", "gpu": 0}),
    ]

    for func_name, kwargs in funcs:
        func = getattr(agg_obj, func_name)
        logger.info(f"Running {func_name} [{source}] x{n_runs} ...")

        for run_idx in range(1, n_runs + 1):
            try:
                if df_local is not None:
                    res, metrics = func(df_local=df_local, **kwargs)
                else:
                    res, metrics = func(**kwargs)

                metrics_list.append({
                    "source": source,
                    "function": func_name,
                    "run": run_idx,
                    "latency_ms": metrics.get("latency_ms", None),
                    "rows": len(res) if res is not None else 0,
                })
                logger.info(f"✓ {func_name} [{source}] run {run_idx}: {metrics.get('latency_ms', 0):.2f} ms")

            except Exception as e:
                logger.warning(f"⚠️ Error in {func_name} [{source}] run {run_idx}: {e}")
                metrics_list.append({
                    "source": source,
                    "function": func_name,
                    "run": run_idx,
                    "latency_ms": None,
                    "rows": 0,
                    "error": str(e),
                })

    return pd.DataFrame(metrics_list)

# === MAIN BENCHMARK ===
def run_benchmark(n_runs=5):
    logger.info("Initializing components...")

    influx = InfluxReader()
    agg_db = DBQueriesAggregation()
    # agg_polars = PolarsAggregations()

    # --- function to fetch raw data ---
    # df_raw, metrics_fetch = fetch_raw_data(influx)
    # logger.info(f"Fetched {len(df_raw):,} rows (fetch latency={metrics_fetch['latency_ms']:.2f} ms)")

    # --- preprocessing ---
    # df_pl, metrics_preprocess = preprocess_raw_data(df_raw)
    # logger.info(f"Preprocessing latency = {metrics_preprocess['latency_ms']:.2f} ms")

    # --- run all aggregations ---
    df_results_db = run_all_aggregations(agg_db, source="InfluxDB-side", n_runs=n_runs)
    # df_results_polars = run_all_aggregations(agg_polars, df_local=df_pl, source="Polars", n_runs=n_runs, is_polars=True)

    df_all = df_results_db # pd.concat([df_results_db, df_results_polars], ignore_index=True)
    df_all["timestamp"] = datetime.now().isoformat(timespec="seconds")

    # --- display ---
    print("\n" + "=" * 70)
    print("🏁 BENCHMARK SUMMARY")
    print("=" * 70)
    summary = (
        df_all.groupby(["source", "function"])["latency_ms"]
        .agg(["mean", "std", "count"])
        .reset_index()
        .sort_values(by="mean")
    )
    pprint(summary)
    print("=" * 70)

    return df_all

if __name__ == "__main__":
    df = run_benchmark(n_runs=5)
    logging.shutdown()