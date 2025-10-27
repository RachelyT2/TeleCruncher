import time
import itertools
import pandas as pd
import polars as pl
import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)

from src.io.influx_reader import InfluxReader

# === setup: choose version to check ===
USE_POLARS = True  # Change to True if you want to test Polars

if USE_POLARS:
    from src.visualization.aggregations.agg_polars import PolarsAggregations as Agg
else:
    from src.visualization.aggregations.simple_aggregation import SimpleAggregations as Agg

# === general parameters ===
TIME_BUCKET = '0.5s'
NUM_RUNS = 3  # Number of runs for each combination

# === Data reading ===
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

# === convert additional columns ===
df_pd['gpu_index'] = pd.to_numeric(df_pd.get('gpu_index', None), errors='coerce')
df_pd['gpu_i_profile'] = df_pd.get('gpu_i_profile', '').astype(str)
df_pd['gpu_i_id'] = df_pd.get('gpu_i_id', '').astype(str)
df_pd['instance_key'] = df_pd['gpu_i_profile'] + "_id_" + df_pd['gpu_i_id']

# === create DataFrame for Polars ===
df_pl = pl.from_pandas(df_pd) if USE_POLARS else None

# === choose active DataFrame based on library ===
df = df_pl if USE_POLARS else df_pd

# === available parameters from the data ===
available_metrics = sorted(df_pd['metric_id'].dropna().unique())
available_gpus = sorted(df_pd['gpu_index'].dropna().unique())
available_profiles = sorted(df_pd['gpu_i_profile'].dropna().unique())

# === functions for testing ===
AGG_FUNCS = {
    "tab1_agg": {"func": "compute_tab1_agg", "params": ["metric", "gpu", "profile"]},
    "tab2_efficiency": {"func": "compute_tab2_efficiency", "params": ["selected_gpu"]},
    "tab3_wide": {"func": "compute_tab3_wide", "params": ["selected_gpu"]},
    "tab5_wide": {"func": "compute_tab5_wide", "params": ["gpu_index"]},
    "tab6_heatmap": {"func": "compute_tab6_heatmap", "params": ["metric"]},
    "tab7_radar": {"func": "compute_tab7_radar", "params": ["selected_gpu"]},
    "tab8_box": {"func": "compute_tab8_box", "params": ["metric", "gpu"]},
}

# === tools for measuring time ===
def time_function(func, df, param_values):
    start = time.perf_counter()
    try:
        result = func(df, **param_values)
    except Exception as e:
        result = None
        print(f"⚠️ Error in {func.__name__} with params {param_values}: {e}")
    end = time.perf_counter()
    return end - start, result

# === create instance of the class ===
agg_instance = Agg()

# === run experiments ===
results = []

for func_name, meta in AGG_FUNCS.items():
    # Get the method from the instance
    func = getattr(agg_instance, meta["func"])
    param_combinations = []

    # Create parameter combinations
    if func_name in ["tab1_agg", "tab8_box"]:
        for metric, gpu, profile in itertools.product(
            available_metrics, available_gpus, [None] + available_profiles
        ):
            params = {"metric": metric, "gpu": gpu}
            if func_name == "tab1_agg":
                params["profile"] = profile
            param_combinations.append(params)
    elif func_name in ["tab2_efficiency", "tab3_wide", "tab7_radar"]:
        for gpu in available_gpus:
            param_combinations.append({"selected_gpu": gpu})
    elif func_name == "tab5_wide":
        for gpu in available_gpus:
            param_combinations.append({"gpu_index": gpu})
    elif func_name == "tab6_heatmap":
        for metric in available_metrics:
            param_combinations.append({"metric": metric})

    # Limit the number of examples
    param_combinations = param_combinations[:10]

    # Run timed executions
    for i in range(NUM_RUNS):
        for params in param_combinations:
            elapsed, _ = time_function(func, df, params)
            results.append({
                "backend": "Polars" if USE_POLARS else "Pandas",
                "function": func_name,
                "params": str(params),
                "run": i + 1,
                "elapsed_sec": elapsed
            })

# === Save the results ===
results_df = pd.DataFrame(results)
out_file = "aggregation_timings.csv"
results_df.to_csv(out_file, index=False)
print(f"✅ Timings saved to {out_file}")
