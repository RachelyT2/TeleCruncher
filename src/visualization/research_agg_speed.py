import numpy as np
import time
import itertools
import pandas as pd
import polars as pl
import os
import sys
import inspect
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)

from src.io.influx_reader import InfluxReader
from src.visualization.aggregations.simple_aggregation import SimpleAggregations
from src.visualization.aggregations.simple_improved_agg import SimpleImprovedAggregations
from src.visualization.aggregations.dask_polars_agg import DaskPolarsAggregations
from src.visualization.aggregations.numba_aggregation import NumbaAggregations
from src.visualization.aggregations.system_aggregation import SystemAggregations
from src.visualization.aggregations.polars_aggregation import PolarsAggregations
from src.visualization.aggregations.dask_aggregation import DaskAggregations

from src.utils.decorators import log_latency
from src.utils.logging_config import setup_logging

# === CRITICAL: Setup logging FIRST ===
logger = setup_logging(
    level=logging.INFO,
    enable_influx=False,  # Disable InfluxDB for benchmark
    enable_sqlite=True,
    source="benchmark"
)
logger.info("Logging initialized for benchmark")

# === general parameters ===
TIME_BUCKET = '0.5s'
NUM_RUNS = 3

# === Data reading ===
logger.info("Reading data from InfluxDB...")
reader = InfluxReader()
query = """
SELECT *
FROM gpu_mig_telemetry_v1
ORDER BY time ASC
LIMIT 20000
"""
df_pd = reader.query(query)

if df_pd is None or df_pd.empty:
    raise RuntimeError("No data returned from InfluxReader")

if 'time' not in df_pd.columns:
    raise RuntimeError("No 'time' column returned from InfluxReader")

logger.info(f"Loaded {len(df_pd)} rows")
df_pd['time'] = pd.to_datetime(df_pd['time'], unit='ns', errors='coerce')

# === convert values to numeric ===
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

df_pd['value_numeric'] = df_pd['value_bits'].apply(convert_value_bits)
df_pd['gpu_index'] = pd.to_numeric(df_pd.get('gpu_index', None), errors='coerce')
df_pd['gpu_i_profile'] = df_pd.get('gpu_i_profile', '').astype(str)
df_pd['gpu_i_id'] = df_pd.get('gpu_i_id', '').astype(str)
df_pd['instance_key'] = df_pd['gpu_i_profile'] + "_id_" + df_pd['gpu_i_id']

# Convert to Polars with proper datetime handling
df_pl = pl.from_pandas(df_pd)

# Fix datetime column for Polars
if 'time' in df_pl.columns:
    df_pl = df_pl.with_columns([
        pl.col('time').cast(pl.Datetime('ns'))
    ])

# === FIX: Ensure DataFrame is fully materialized ===
df_pl = df_pl.rechunk()
df_pl = df_pl.clone()  # Force deep copy to avoid reference issues

# Verify columns exist
polars_cols = df_pl.columns
logger.info(f"Polars DataFrame columns: {polars_cols}")
if 'value_numeric' not in polars_cols:
    logger.warning("⚠️ 'value_numeric' column missing in Polars DataFrame")

# === Map each class to compatible dataframe types ===
class_dataframe_mapping = {
    DaskAggregations: {"Pandas": df_pd},
    PolarsAggregations: {"Polars": df_pl},
    NumbaAggregations: {"Pandas": df_pd},
    SystemAggregations: {"Pandas": df_pd},
    SimpleImprovedAggregations: {"Pandas": df_pd},
    SimpleAggregations: {"Pandas": df_pd},
    DaskPolarsAggregations: {"Polars": df_pl},
}

# === available parameters from the data ===
available_metrics = sorted(df_pd['metric_id'].dropna().unique())
available_gpus = sorted(df_pd['gpu_index'].dropna().unique())
available_profiles = sorted(df_pd['gpu_i_profile'].dropna().unique())

logger.info(f"Found {len(available_metrics)} metrics, {len(available_gpus)} GPUs, {len(available_profiles)} profiles")

# === functions metadata ===
AGG_FUNCS = {
    "tab1_agg": {"params": ["metric", "gpu", "profile"]},
    "tab2_efficiency": {"params": ["selected_gpu"]},
    "tab3_wide": {"params": ["selected_gpu"]},
    "tab5_wide": {"params": ["gpu_index"]},
    "tab6_heatmap": {"params": ["metric"]},
    "tab7_radar": {"params": ["selected_gpu"]},
    "tab8_box": {"params": ["metric", "gpu"]},
}

# === classes to test ===
CLASSES_TO_TEST = [PolarsAggregations, SimpleAggregations, DaskAggregations,NumbaAggregations, SystemAggregations, SimpleImprovedAggregations] #DaskPolarsAggregations

# === Shared data for threads ===
shared_data = {
    "pandas": df_pd,
    "polars": df_pl.clone()  # Clone creates eager copy
}

# === helper function for timing ===
def time_function(instance_name, func_name, func, df_type, param_values, run):
    """Access shared DataFrame based on df_type"""
    df = shared_data[df_type.lower()]
    
    # For Polars, create a fresh clone for each call
    if df_type.lower() == "polars":
        df = df.clone()
        
    start = time.perf_counter()
    result = None
    error = None
    metrics = None
    
    try:
        # convert numpy types to native Python
        param_values = {k: int(v) if isinstance(v, (np.integer, np.int64, np.int32)) else v
                        for k, v in param_values.items()}

        # Inspect function signature
        sig = inspect.signature(func)
        param_order = list(sig.parameters.keys())
        
        # Pass df as first argument
        if 'df_local' in param_order:
            args = [df]
            for p in param_order[1:]:
                if p in param_values:
                    args.append(param_values[p])
            
            # Handle decorator return value (result, metrics) or just result
            func_result = func(*args)
            if isinstance(func_result, tuple) and len(func_result) == 2:
                result, metrics = func_result
            else:
                result = func_result
        else:
            # Old signature without df_local
            args = [param_values[p] for p in param_order if p in param_values]
            func_result = func(*args)
            if isinstance(func_result, tuple) and len(func_result) == 2:
                result, metrics = func_result
            else:
                result = func_result

    except Exception as e:
        error = str(e)
        logger.error(f"⚠️ {instance_name}.{func_name} failed: {e}", exc_info=False)
    
    elapsed = time.perf_counter() - start
    
    return {
        "backend": instance_name,
        "function": func_name,
        "params": str(param_values),
        "run": run,
        "elapsed_sec": elapsed,
        "success": error is None,
        "error": error,
        "result_rows": len(result) if result is not None and hasattr(result, '__len__') else None
    }

# === generate parameter combinations ===
def generate_param_combinations(func_name):
    combos = []
    if func_name in ["tab1_agg", "tab8_box"]:
        for metric, gpu, profile in itertools.product(
            available_metrics[:2],
            available_gpus[:2],
            [None] + available_profiles[:1]
        ):
            params = {"metric": metric, "gpu": gpu}
            if func_name == "tab1_agg":
                params["profile"] = profile
            combos.append(params)
    elif func_name in ["tab2_efficiency", "tab3_wide", "tab7_radar"]:
        for gpu in available_gpus[:2]:
            combos.append({"selected_gpu": gpu})
    elif func_name == "tab5_wide":
        for gpu in available_gpus[:2]:
            combos.append({"gpu_index": gpu})
    elif func_name == "tab6_heatmap":
        for metric in available_metrics[:2]:
            combos.append({"metric": metric})
    return combos

# === main execution ===
logger.info(f"🚀 Starting benchmark with {NUM_RUNS} runs per combination...")
results = []

# Calculate total tasks
total_tasks = 0
for cls in CLASSES_TO_TEST:
    compatible_dfs = class_dataframe_mapping.get(cls, {"Pandas": df_pd})
    for func_name in AGG_FUNCS.keys():
        param_combinations = generate_param_combinations(func_name)
        total_tasks += len(param_combinations) * NUM_RUNS * len(compatible_dfs)

logger.info(f"📋 Total tasks to execute: {total_tasks}")

with ThreadPoolExecutor(max_workers=os.cpu_count()) as executor:
    futures = []

    for func_name, meta in AGG_FUNCS.items():
        param_combinations = generate_param_combinations(func_name)

        for params in param_combinations:
            for run_idx in range(NUM_RUNS):
                # For each combination of parameters, send all implementations in parallel
                for cls in CLASSES_TO_TEST:
                    instance = cls() if cls != SystemAggregations else cls(df_pd, schema_id=0)
                    instance.source = "benchmark"
                    func = getattr(instance, f"compute_{func_name}")
                    compatible_dfs = class_dataframe_mapping.get(cls, {"Pandas": df_pd})

                    for df_name in compatible_dfs.keys():
                        futures.append(
                            executor.submit(
                                time_function,
                                f"{cls.__name__}_{df_name}",
                                func_name,
                                func,
                                df_name,
                                params,
                                run_idx + 1
                            )
                        )

    # Collect results as they complete
    results = [f.result() for f in as_completed(futures)]

logger.info(f"All {total_tasks} tasks completed")

# === save results ===
results_df = pd.DataFrame(results)
output_csv = "aggregation_timings_parallel.csv"
results_df.to_csv(output_csv, index=False)

successful = len([r for r in results if r['success']])
failed = len([r for r in results if not r['success']])

# Summary statistics
if successful > 0:
    avg_time = results_df[results_df['success']]['elapsed_sec'].mean()
    logger.info(f"Average execution time: {avg_time*1000:.2f} ms")

logger.info(f"Results saved to {output_csv}")
logger.info(f"Successful runs: {successful}")
logger.info(f"Failed runs: {failed}")
logger.info(f"SQLite metrics database: logs.db")

# Show sample of results
print("\n" + "="*60)
print("BENCHMARK SUMMARY")
print("="*60)
print(f"Total tasks: {total_tasks}")
print(f"Successful: {successful}")
print(f"Failed: {failed}")
if successful > 0:
    print(f"Average time: {avg_time*1000:.2f} ms")
print("="*60)

# Properly close logging handlers
logging.shutdown()
