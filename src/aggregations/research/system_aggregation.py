import pandas as pd
from concurrent.futures import ThreadPoolExecutor
from src.utils.decorators import measure_performance_streaming, auto_streaming_wrapper
from src.utils.redis_client import redis_client
from src.telemetry.schema_loader import SCHEMA_METADATA
from typing import Dict, Any
from src.visualization.aggregations.mig_aggregations import MigAggregations
from src.telemetry.redis_tag_stats import RedisTagStats


class CachedData:
    """Cache class for preprocessed columns to avoid repeated computation."""
    def __init__(self, df: pd.DataFrame):
        # Create a copy to avoid modifying the original
        self.df = df.copy()
        
        # Ensure time column is datetime
        if 'time' in self.df.columns:
            self.df['time'] = pd.to_datetime(self.df['time'])
            # Pre-compute common time buckets
            self.df['time_bucket_1s'] = self.df['time'].dt.floor('1s')
            self.df['time_bucket_5s'] = self.df['time'].dt.floor('5s')
        else:
            raise ValueError("DataFrame must contain 'time' column")


class SystemAggregations(MigAggregations):
    def __init__(self, cached_data_or_df, schema_id: int):
        # If you get a DataFrame, wrap it in CachedData
        if isinstance(cached_data_or_df, pd.DataFrame):
            self.cached_data = CachedData(cached_data_or_df)
        else:
            self.cached_data = cached_data_or_df
        self.schema_id = schema_id

    # --- compute functions with Time Bucket ---
    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab1_agg(self, df_local, metric, gpu, profile=None, time_bucket='5s'):
        """
        Fixed version: accepts df_local as parameter for thread safety
        """
        # Check if pre-computed bucket exists
        bucket_col = f"time_bucket_{time_bucket}"
        if bucket_col not in df_local.columns:
            # Need to compute bucket on-the-fly
            df_local = df_local.copy()
            df_local[bucket_col] = df_local['time'].dt.floor(time_bucket)

        filt = df_local[(df_local['metric_id'] == metric) & (df_local['gpu_index'] == float(gpu))]
        if profile:
            filt = filt[filt['gpu_i_profile'] == profile]
        if filt.empty:
            return None

        for _, row in filt.iterrows():
            RedisTagStats.update_tag_frequencies(self.schema_id, row.to_dict())

        agg = filt.groupby([bucket_col, 'instance_key'])['value_numeric'].mean()\
                   .reset_index().rename(columns={bucket_col:'time'})
        return agg

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab2_efficiency(self, df_local, selected_gpu):
        """
        Fixed version: properly handles pivot_table columns
        """
        df_filtered = df_local[df_local['gpu_index'] == float(selected_gpu)].copy()
        
        df_eff = df_filtered.pivot_table(
            index=['gpu_i_profile','gpu_i_id'],
            values='value_numeric',
            columns='metric_id',
            aggfunc='mean'
        )
        
        # Check required metrics exist
        if 'GPU_UTILIZATION' not in df_eff.columns or 'POWER_USAGE' not in df_eff.columns:
            return None

        # Reset index to make gpu_i_profile and gpu_i_id regular columns
        df_eff = df_eff.reset_index()
        
        # Calculate efficiency
        df_eff['efficiency'] = df_eff['GPU_UTILIZATION'] / df_eff['POWER_USAGE'].replace(0, 1)
        return df_eff

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab3_wide(self, df_local, selected_gpu, time_bucket='1s'):
        """
        Fixed version: thread-safe copy and proper column handling
        """
        # Filter first
        df_filtered = df_local[df_local['gpu_index'] == float(selected_gpu)].copy()
        
        # Check if pre-computed bucket exists in FILTERED data
        bucket_col = f"time_bucket_{time_bucket}"
        if bucket_col not in df_filtered.columns:
            # Need to compute bucket on-the-fly
            df_filtered[bucket_col] = df_filtered['time'].dt.floor(time_bucket)

        for _, row in df_filtered.iterrows():
            RedisTagStats.update_tag_frequencies(self.schema_id, row.to_dict())

        df_wide = df_filtered.pivot_table(
            index=[bucket_col, 'gpu_i_profile', 'gpu_i_id'],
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
        """
        Fixed version: thread-safe
        """
        # Check if pre-computed bucket exists
        bucket_col = f"time_bucket_{time_bucket}"
        if bucket_col not in df_local.columns:
            # Need to compute bucket on-the-fly
            df_local = df_local.copy()
            df_local[bucket_col] = df_local['time'].dt.floor(time_bucket)

        df_filtered = df_local[df_local['gpu_index'] == float(gpu_index)].copy()

        df_wide = df_filtered.pivot_table(
            index=[bucket_col,'gpu_i_profile','gpu_i_id'],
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
        """
        Fixed version: accepts df_local parameter
        """
        heatmap_df = df_local[df_local['metric_id'] == metric].groupby(
            ['gpu_index', 'gpu_i_profile']
        )['value_numeric'].mean().reset_index()
        return heatmap_df

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab7_radar(self, df_local, selected_gpu):
        """
        Fixed version: proper df_local assignment before filtering
        """
        df_filtered = df_local[df_local['gpu_index'] == float(selected_gpu)].copy()
        
        radar_df = df_filtered.groupby(['gpu_i_profile','metric_id'])['value_numeric'].mean().reset_index()
        radar_wide = radar_df.pivot(index='gpu_i_profile', columns='metric_id', values='value_numeric').fillna(0)
        return radar_wide

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab8_box(self, df_local, metric, gpu):
        """
        Fixed version: accepts df_local parameter
        """
        filt = df_local[(df_local['metric_id'] == metric) & (df_local['gpu_index'] == float(gpu))].copy()
        return filt

    def compute_all_parallel(self, selected_gpu):
        """Run multiple tabs in parallel using threads."""
        df_local = self.cached_data.df.copy()  # Create copy for thread safety
        
        funcs = [
            lambda: self.compute_tab1_agg(df_local.copy(), 'GPU_UTILIZATION', selected_gpu),
            lambda: self.compute_tab3_wide(df_local.copy(), selected_gpu),
            lambda: self.compute_tab5_wide(df_local.copy(), selected_gpu),
            lambda: self.compute_tab7_radar(df_local.copy(), selected_gpu)
        ]
        with ThreadPoolExecutor() as ex:
            results = list(ex.map(lambda f: f(), funcs))
        return results