import pandas as pd
import numpy as np
import os
import sys
from numba import njit, prange

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)
from src.visualization.aggregations.mig_aggregations import MigAggregations
from src.utils.decorators import measure_performance_streaming, auto_streaming_wrapper



import numpy as np
from numba import njit, typed, float64, int64

from numba import njit
import numpy as np

from numba import njit
import numpy as np

@njit
def mean_by_key_safe(time_buckets, instance_keys, values):
    n = len(time_buckets)
    # create an array of indices
    idx = np.arange(n)

    # sort by time_bucket then instance_key (simple bubble sort, can be improved)
    for i in range(n):
        for j in range(0, n-i-1):
            if (time_buckets[idx[j]] > time_buckets[idx[j+1]]) or \
               (time_buckets[idx[j]] == time_buckets[idx[j+1]] and instance_keys[idx[j]] > instance_keys[idx[j+1]]):
                idx[j], idx[j+1] = idx[j+1], idx[j]

    # arrays for average and count
    unique_keys = []
    sums = []
    counts = []

    if n == 0:
        return np.array(unique_keys, dtype=np.int64), np.array(sums, dtype=np.float64), np.array(counts, dtype=np.int64)

    # initialize current values
    current_key = instance_keys[idx[0]]
    current_sum = values[idx[0]]
    current_count = 1

    for i in range(1, n):
        key = instance_keys[idx[i]]
        val = values[idx[i]]
        if key == current_key:
            current_sum += val
            current_count += 1
        else:
            unique_keys.append(current_key)
            sums.append(current_sum / current_count)
            counts.append(current_count)

            current_key = key
            current_sum = val
            current_count = 1

    # last addition
    unique_keys.append(current_key)
    sums.append(current_sum / current_count)
    counts.append(current_count)

    return np.array(unique_keys, dtype=np.int64), np.array(sums, dtype=np.float64), np.array(counts, dtype=np.int64)



class NumbaAggregations(MigAggregations):

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab1_agg(self, df_local, metric, gpu, profile=None, time_bucket='5s'):
        df_local = df_local.copy()
        df_local['time'] = pd.to_datetime(df_local['time'])
        df_local['time_bucket'] = df_local['time'].dt.floor(time_bucket)

        filt = df_local[(df_local['metric_id'] == metric) & (df_local['gpu_index'] == float(gpu))]
        if profile:
            filt = filt[filt['gpu_i_profile'] == profile]
        if filt.empty:
            return None

        # map instance_key to integers
        instance_map = {k: i for i, k in enumerate(filt['instance_key'].unique())}
        filt = filt.copy()
        filt['instance_numeric'] = filt['instance_key'].map(instance_map)

        tb = filt['time_bucket'].astype('int64').to_numpy()
        ik = filt['instance_numeric'].to_numpy()
        vals = filt['value_numeric'].to_numpy()

        out_key, out_mean, out_count = mean_by_key_safe(tb, ik, vals)

        # map key back to time_bucket and instance
        out_time = out_key // 10**8
        out_instance_idx = out_key % 10**8
        reverse_map = {v: k for k, v in instance_map.items()}
        instance_names = [reverse_map[i] for i in out_instance_idx]

        agg = pd.DataFrame({
            'time': pd.to_datetime(out_time),
            'instance_key': instance_names,
            'value_numeric': out_mean
        })
        return agg


    @measure_performance_streaming
    @auto_streaming_wrapper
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

    @measure_performance_streaming
    @auto_streaming_wrapper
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

    @measure_performance_streaming
    @auto_streaming_wrapper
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

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab6_heatmap(self, df_local, metric):
        heatmap_df = df_local[df_local['metric_id'] == metric].groupby(
            ['gpu_index', 'gpu_i_profile']
        )['value_numeric'].mean().reset_index()
        return heatmap_df

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab7_radar(self, df_local, selected_gpu):
        df_local = df_local[df_local['gpu_index'] == float(selected_gpu)]
        radar_df = df_local.groupby(['gpu_i_profile','metric_id'])['value_numeric'].mean().reset_index()
        radar_wide = radar_df.pivot(index='gpu_i_profile', columns='metric_id', values='value_numeric').fillna(0)
        return radar_wide

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab8_box(self, df_local, metric, gpu):
        filt = df_local[(df_local['metric_id'] == metric) & (df_local['gpu_index'] == float(gpu))]
        return filt
