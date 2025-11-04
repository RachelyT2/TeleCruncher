import pandas as pd
import polars as pl
import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)
from src.visualization.aggregations.mig_aggregations import MigAggregations
from src.utils.decorators import measure_performance_streaming, auto_streaming_wrapper



class SimpleAggregations(MigAggregations):
    """
    Simple aggregations that work with both Pandas and Polars DataFrames.
    All compute functions now properly accept df_local as first parameter.
    """
        
    # --- compute functions with Time Bucket ---
    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab1_agg(self, df_local, metric, gpu, profile=None, time_bucket='5s'):
        """Compute time-bucketed aggregation for a specific metric and GPU"""
        df_local = df_local.copy()
        df_local['time'] = pd.to_datetime(df_local['time'])
        df_local['time_bucket'] = df_local['time'].dt.floor(time_bucket)
        
        filt = df_local[(df_local['metric_id'] == metric) & (df_local['gpu_index'] == float(gpu))]
        if profile:
            filt = filt[filt['gpu_i_profile'] == profile]
        if filt.empty:
            return None
        agg = filt.groupby(['time_bucket','instance_key'])['value_numeric'].mean().reset_index().rename(columns={'time_bucket':'time'})
        return agg

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab2_efficiency(self, df_local, selected_gpu):
        """Compute efficiency metrics (GPU utilization / Power usage)"""
        # --- Filter by selected GPU(s) ---
        if selected_gpu is not None:
            if isinstance(selected_gpu, (list, tuple, set)):
                df_local = df_local[df_local['gpu_index'].isin(selected_gpu)]
            else:
                df_local = df_local[df_local['gpu_index'] == selected_gpu]

        # --- Pivot and compute mean values ---
        df_eff = df_local.pivot_table(
            index=['gpu_i_profile', 'gpu_i_id'],
            values=['value_numeric'],
            columns=['metric_id'],
            aggfunc='mean'
        ).reset_index()
        
        # --- Check that required metrics exist ---
        if 'GPU_UTILIZATION' not in df_eff.columns.get_level_values(1) or \
        'POWER_USAGE' not in df_eff.columns.get_level_values(1):
            return None
        
        # --- Flatten MultiIndex columns ---
        df_eff.columns = ['gpu_i_profile', 'gpu_i_id'] + [c[1] for c in df_eff.columns[2:]]
        
        # --- Compute efficiency ---
        df_eff['efficiency'] = df_eff['GPU_UTILIZATION'] / df_eff['POWER_USAGE']
        
        return df_eff

    # 2. Tab2: Efficiency (GPU Util / Power)
    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab2_efficiency(self, selected_gpu):
        """
        Equivalent to:
        - Filter by GPU(s)
        - Pivot by metric_id
        - Compute mean for GPU_UTILIZATION and POWER_USAGE
        - Calculate efficiency = GPU_UTILIZATION / POWER_USAGE
        """
        gpu_filter = (
            f"gpu_index IN ({','.join(map(str, selected_gpu))})"
            if isinstance(selected_gpu, (list, tuple, set))
            else f"gpu_index = {int(selected_gpu)}"
        )
        query = f"""
        SELECT
            gpu_i_profile,
            gpu_i_id,
            AVG(CASE WHEN metric_id = 'GPU_UTILIZATION' THEN CAST(value_bits AS FLOAT) END) AS GPU_UTILIZATION,
            AVG(CASE WHEN metric_id = 'POWER_USAGE' THEN CAST(value_bits AS FLOAT) END) AS POWER_USAGE,
            AVG(CASE WHEN metric_id = 'GPU_UTILIZATION' THEN CAST(value_bits AS FLOAT) END) /
            NULLIF(AVG(CASE WHEN metric_id = 'POWER_USAGE' THEN CAST(value_bits AS FLOAT) END), 0) AS efficiency
        FROM gpu_mig_telemetry_v1
        WHERE {gpu_filter}
          AND metric_id IN ('GPU_UTILIZATION', 'POWER_USAGE')
        GROUP BY gpu_i_profile, gpu_i_id
        HAVING AVG(CASE WHEN metric_id = 'GPU_UTILIZATION' THEN CAST(value_bits AS FLOAT) END) IS NOT NULL
           AND AVG(CASE WHEN metric_id = 'POWER_USAGE' THEN CAST(value_bits AS FLOAT) END) IS NOT NULL
        """
        return self.reader.query(query)

    # 3. Tab3: Wide format (GPU_UTIL + TEMPERATURE)
    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab3_wide(self, selected_gpu, time_bucket='1s'):
        """
        Equivalent to:
        - Filter by GPU
        - Floor time to bucket
        - Pivot by metric_id to get GPU_UTILIZATION and TEMPERATURE
        - Drop rows with NULL values
        """
        query = f"""
        SELECT
            date_bin('{time_bucket}', time) AS time,
            gpu_i_profile,
            gpu_i_id,
            AVG(CASE WHEN metric_id = 'GPU_UTILIZATION' THEN CAST(value_bits AS FLOAT) END) AS GPU_UTILIZATION,
            AVG(CASE WHEN metric_id = 'TEMPERATURE' THEN CAST(value_bits AS FLOAT) END) AS TEMPERATURE
        FROM gpu_mig_telemetry_v1
        WHERE gpu_index = {int(selected_gpu)}
          AND metric_id IN ('GPU_UTILIZATION', 'TEMPERATURE')
        GROUP BY time, gpu_i_profile, gpu_i_id
        HAVING AVG(CASE WHEN metric_id = 'GPU_UTILIZATION' THEN CAST(value_bits AS FLOAT) END) IS NOT NULL
           AND AVG(CASE WHEN metric_id = 'TEMPERATURE' THEN CAST(value_bits AS FLOAT) END) IS NOT NULL
        ORDER BY time ASC
        """
        return self.reader.query(query)

    # 4. Tab5: Wide format (MEMORY_UTIL + POWER_USAGE)
    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab5_wide(self, gpu_index, time_bucket='1s'):
        """
        Equivalent to:
        - Filter by GPU
        - Floor time to bucket
        - Pivot by metric_id to get MEMORY_UTILIZATION and POWER_USAGE
        - Drop rows with NULL values
        """
        query = f"""
        SELECT
            date_bin('{time_bucket}', time) AS time,
            gpu_i_profile,
            gpu_i_id,
            AVG(CASE WHEN metric_id = 'MEMORY_UTILIZATION' THEN CAST(value_bits AS FLOAT) END) AS MEMORY_UTILIZATION,
            AVG(CASE WHEN metric_id = 'POWER_USAGE' THEN CAST(value_bits AS FLOAT) END) AS POWER_USAGE
        FROM gpu_mig_telemetry_v1
        WHERE gpu_index = {int(gpu_index)}
          AND metric_id IN ('MEMORY_UTILIZATION', 'POWER_USAGE')
        GROUP BY time, gpu_i_profile, gpu_i_id
        HAVING AVG(CASE WHEN metric_id = 'MEMORY_UTILIZATION' THEN CAST(value_bits AS FLOAT) END) IS NOT NULL
           AND AVG(CASE WHEN metric_id = 'POWER_USAGE' THEN CAST(value_bits AS FLOAT) END) IS NOT NULL
        ORDER BY time ASC
        """
        return self.reader.query(query)

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab6_heatmap(self, df_local, metric):
        """Compute heatmap data for a specific metric across GPUs and profiles"""
        heatmap_df = df_local[df_local['metric_id'] == metric].groupby(
            ['gpu_index', 'gpu_i_profile']
        )['value_numeric'].mean().reset_index()
        return heatmap_df

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab7_radar(self, df_local, selected_gpu):
        """Compute radar chart data for a specific GPU"""
        df_local = df_local[df_local['gpu_index'] == float(selected_gpu)]
        radar_df = df_local.groupby(['gpu_i_profile','metric_id'])['value_numeric'].mean().reset_index()
        radar_wide = radar_df.pivot(index='gpu_i_profile', columns='metric_id', values='value_numeric').fillna(0)
        return radar_wide

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab8_box(self, df_local, metric, gpu):
        """Get raw data for box plot"""
        filt = df_local[(df_local['metric_id'] == metric) & (df_local['gpu_index'] == float(gpu))]
        return filt