import pandas as pd
import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)

from src.utils.decorators import log_latency

@log_latency
def compute_tab1_agg(df_local, metric, gpu, profile=None):
    filt = df_local[(df_local['metric_id'] == metric) & (df_local['gpu_index'] == float(gpu))]
    if profile:
        filt = filt[filt['gpu_i_profile'] == profile]
    if filt.empty:
        return None
    agg = filt.groupby(['time_bucket','instance_key'])['value_numeric'].mean().reset_index().rename(columns={'time_bucket':'time'})
    return agg


# --- פונקציה נפרדת לחישוב יעילות ---
@log_latency
def compute_tab2_efficiency(df_local, selected_gpu):
    df_eff = df_local.pivot_table(
        index=['gpu_i_profile','gpu_i_id'],
        values=['value_numeric'],
        columns=['metric_id'],
        aggfunc='mean'
    ).reset_index()

    if 'GPU_UTILIZATION' not in df_eff.columns.get_level_values(1) or 'POWER_USAGE' not in df_eff.columns.get_level_values(1):
        return None
    
    df_eff.columns = ['gpu_i_profile','gpu_i_id'] + [c[1] for c in df_eff.columns[2:]]
    df_eff['efficiency'] = df_eff['GPU_UTILIZATION'] / df_eff['POWER_USAGE']
    return df_eff

# --- פונקציה נפרדת לאגרגציה עבור Tab 3 ---
@log_latency
def compute_tab3_wide(df_local, selected_gpu):
    df_local = df_local[df_local['gpu_index'] == float(selected_gpu)]

    # Convert to time and round to second resolution
    df_local['time'] = pd.to_datetime(df_local['time'])
    df_local['time'] = df_local['time'].dt.floor('1s')

    df_wide = df_local.pivot_table(
        index=['time', 'gpu_i_profile', 'gpu_i_id'],
        columns='metric_id',
        values='value_numeric',
        aggfunc='mean'
    ).reset_index()

    if not {'GPU_UTILIZATION','TEMPERATURE'}.issubset(df_wide.columns):
        return None

    df_wide = df_wide.dropna(subset=['GPU_UTILIZATION','TEMPERATURE'])
    return df_wide

# --- פונקציה נפרדת לאגרגציה עבור Tab 5 ---
@log_latency
def compute_tab5_wide(df_local, gpu_index):
    # Convert to time and round to second resolution
    df_local['time'] = pd.to_datetime(df_local['time'])
    df_local['time'] = df_local['time'].dt.floor('1s')

    # Filter by GPU Index
    df_local = df_local[df_local['gpu_index'] == float(gpu_index)]

    df_wide = df_local.pivot_table(
        index=['time','gpu_i_profile','gpu_i_id'],
        columns='metric_id',
        values='value_numeric',
        aggfunc='mean'
    ).reset_index()

    if not {'MEMORY_UTILIZATION','POWER_USAGE'}.issubset(df_wide.columns):
        return None

    df_wide = df_wide.dropna(subset=['MEMORY_UTILIZATION','POWER_USAGE'])
    return df_wide


# --- פונקציה נפרדת לאגרגציה עבור Tab 6 ---
@log_latency
def compute_tab6_heatmap(df_local, metric):
    heatmap_df = df_local[df_local['metric_id'] == metric].groupby(
        ['gpu_index', 'gpu_i_profile']
    )['value_numeric'].mean().reset_index()
    return heatmap_df

# --- פונקציה נפרדת לאגרגציה עבור Tab 7 (Radar Chart) ---
@log_latency
def compute_tab7_radar(df_local, selected_gpu):
    df_local = df_local[df_local['gpu_index'] == float(selected_gpu)]
    radar_df = df_local.groupby(['gpu_i_profile','metric_id'])['value_numeric'].mean().reset_index()
    radar_wide = radar_df.pivot(index='gpu_i_profile', columns='metric_id', values='value_numeric').fillna(0)
    return radar_wide

# --- פונקציה נפרדת לאגרגציה עבור Tab 8 (Box Plot) ---
@log_latency
def compute_tab8_box(df_local, metric, gpu):
    filt = df_local[(df_local['metric_id'] == metric) & (df_local['gpu_index'] == float(gpu))]
    return filt
