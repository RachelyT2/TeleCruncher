import pandas as pd
import numpy as np
import os
import sys
from numba import njit, prange

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)
from src.visualization.aggregations.mig_aggregations import MigAggregations
from src.utils.decorators import log_latency


# === פונקציות עזר ממואצות ב־Numba ===
@njit(parallel=True, nogil=True)
def mean_by_key(time_buckets, instance_keys, values):
    """
    ממוצע לפי (time_bucket, instance_key)
    מניח שכל המערכים באורך זהה וממוינים באותו סדר.
    """
    unique_keys = []
    sums = []
    counts = []

    for i in prange(len(values)):
        key = (time_buckets[i], instance_keys[i])
        found = False
        for j in range(len(unique_keys)):
            if unique_keys[j] == key:
                sums[j] += values[i]
                counts[j] += 1
                found = True
                break
        if not found:
            unique_keys.append(key)
            sums.append(values[i])
            counts.append(1)

    out_time = np.empty(len(unique_keys), dtype=np.float64)
    out_instance = np.empty(len(unique_keys), dtype=np.float64)
    out_mean = np.empty(len(unique_keys), dtype=np.float64)

    for i in prange(len(unique_keys)):
        out_time[i] = unique_keys[i][0]
        out_instance[i] = unique_keys[i][1]
        out_mean[i] = sums[i] / counts[i]

    return out_time, out_instance, out_mean


class NumbaAggregations(MigAggregations):

    # --- compute functions with Time Bucket ---
    @log_latency
    def compute_tab1_agg(self, df_local, metric, gpu, profile=None, time_bucket='5s'):
        df_local = df_local.copy()
        df_local['time'] = pd.to_datetime(df_local['time'])
        df_local['time_bucket'] = df_local['time'].dt.floor(time_bucket)

        filt = df_local[(df_local['metric_id'] == metric) & (df_local['gpu_index'] == float(gpu))]
        if profile:
            filt = filt[filt['gpu_i_profile'] == profile]
        if filt.empty:
            return None

        # --- תיקון כאן: instance_key הוא טקסטואלי, ניצור מיפוי נומרי זמני ---
        instance_map = {k: i for i, k in enumerate(filt['instance_key'].unique())}
        filt = filt.copy()  # יוצרים עותק כדי להימנע מה-warning
        filt.loc[:, 'instance_numeric'] = filt['instance_key'].map(instance_map)


        # המרת הנתונים ל־NumPy arrays נומריים בלבד
        tb = filt['time_bucket'].astype('int64').to_numpy()
        ik = filt['instance_numeric'].astype('float64').to_numpy()
        vals = filt['value_numeric'].astype('float64').to_numpy()

        # חישוב ממוצעים ממואץ
        out_time, out_instance, out_mean = mean_by_key(tb, ik, vals)

        # החזרה למפתחות מקוריים
        reverse_map = {v: k for k, v in instance_map.items()}
        instance_names = [reverse_map[int(i)] for i in out_instance]

        agg = pd.DataFrame({
            'time': pd.to_datetime(out_time),
            'instance_key': instance_names,
            'value_numeric': out_mean
        })
        return agg

    @log_latency
    def compute_tab2_efficiency(self, df_local, selected_gpu):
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

    @log_latency
    def compute_tab3_wide(self, df_local, selected_gpu, time_bucket='1s'):
        df_local = df_local.copy()
        df_local['time'] = pd.to_datetime(df_local['time'])
        df_local['time'] = df_local['time'].dt.floor(time_bucket)
        df_local = df_local[df_local['gpu_index'] == float(selected_gpu)]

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

    @log_latency
    def compute_tab5_wide(self, df_local, gpu_index, time_bucket='1s'):
        df_local = df_local.copy()
        df_local['time'] = pd.to_datetime(df_local['time'])
        df_local['time'] = df_local['time'].dt.floor(time_bucket)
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

    @log_latency
    def compute_tab6_heatmap(self, df_local, metric):
        heatmap_df = df_local[df_local['metric_id'] == metric].groupby(
            ['gpu_index', 'gpu_i_profile']
        )['value_numeric'].mean().reset_index()
        return heatmap_df

    @log_latency
    def compute_tab7_radar(self, df_local, selected_gpu):
        df_local = df_local[df_local['gpu_index'] == float(selected_gpu)]
        radar_df = df_local.groupby(['gpu_i_profile','metric_id'])['value_numeric'].mean().reset_index()
        radar_wide = radar_df.pivot(index='gpu_i_profile', columns='metric_id', values='value_numeric').fillna(0)
        return radar_wide

    @log_latency
    def compute_tab8_box(self, df_local, metric, gpu):
        filt = df_local[(df_local['metric_id'] == metric) & (df_local['gpu_index'] == float(gpu))]
        return filt
