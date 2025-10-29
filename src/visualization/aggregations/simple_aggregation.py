import pandas as pd
import polars as pl
import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)
from src.visualization.aggregations.mig_aggregations import MigAggregations
from src.utils.decorators import measure_performance


class SimpleAggregations(MigAggregations):
    """
    Simple aggregations that work with both Pandas and Polars DataFrames.
    All compute functions now properly accept df_local as first parameter.
    """
    
    def _is_polars(self, df):
        """Check if dataframe is Polars"""
        return isinstance(df, pl.DataFrame)
    
    def _ensure_datetime_polars(self, df, time_bucket=None):
        """Ensure time column is datetime in Polars and optionally create bucket"""
        # Check if time column is string or datetime
        time_dtype = df.schema["time"]
        
        if time_dtype == pl.Utf8:
            # String - need to parse
            df = df.with_columns(
                pl.col("time").str.strptime(pl.Datetime, "%Y-%m-%d %H:%M:%S%.f", strict=False)
            )
        elif time_dtype not in [pl.Datetime, pl.Datetime("ns"), pl.Datetime("us"), pl.Datetime("ms")]:
            # Not datetime - try to cast
            df = df.with_columns(pl.col("time").cast(pl.Datetime))
        
        # Add time bucket if requested
        if time_bucket:
            df = df.with_columns(
                pl.col("time").dt.truncate(time_bucket).alias("time_bucket")
            )
        
        return df
    
    # --- compute functions with Time Bucket ---
    @measure_performance
    def compute_tab1_agg(self, df_local, metric, gpu, profile=None, time_bucket='5s'):
        """Compute time-bucketed aggregation for a specific metric and GPU"""
        if self._is_polars(df_local):
            # Polars implementation
            df_local = self._ensure_datetime_polars(df_local, time_bucket)
            
            filt = df_local.filter(
                (pl.col("metric_id") == metric) & (pl.col("gpu_index") == float(gpu))
            )
            if profile:
                filt = filt.filter(pl.col("gpu_i_profile") == profile)
            if filt.is_empty():
                return None
            agg = (
                filt.group_by(["time_bucket", "instance_key"])
                .agg(pl.col("value_numeric").mean())
                .rename({"time_bucket": "time"})
            )
            return agg.to_pandas()
        else:
            # Pandas implementation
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

    @measure_performance
    def compute_tab2_efficiency(self, df_local, selected_gpu):
        """Compute efficiency metrics (GPU utilization / Power usage)"""
        if self._is_polars(df_local):
            # Polars implementation
            df_eff = (
                df_local.group_by(["gpu_i_profile", "gpu_i_id", "metric_id"])
                .agg(pl.col("value_numeric").mean())
                .pivot(
                    values="value_numeric",
                    index=["gpu_i_profile", "gpu_i_id"],
                    columns="metric_id"
                )
            )
            if not {"GPU_UTILIZATION", "POWER_USAGE"}.issubset(set(df_eff.columns)):
                return None
            df_eff = df_eff.with_columns(
                (pl.col("GPU_UTILIZATION") / pl.col("POWER_USAGE")).alias("efficiency")
            )
            return df_eff.to_pandas()
        else:
            # Pandas implementation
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

    @measure_performance
    def compute_tab3_wide(self, df_local, selected_gpu, time_bucket='1s'):
        """Compute wide format data for specific GPU with time buckets"""
        if self._is_polars(df_local):
            # Polars implementation - handle both string and datetime columns
            if df_local.schema["time"] == pl.Utf8:
                df_local = df_local.with_columns(
                    pl.col("time").str.strptime(pl.Datetime, "%Y-%m-%d %H:%M:%S%.f", strict=False)
                )
            df_local = (
                df_local.with_columns(
                    pl.col("time").dt.truncate(time_bucket).alias("time")
                )
                .filter(pl.col("gpu_index") == float(selected_gpu))
            )
            df_wide = (
                df_local.group_by(["time", "gpu_i_profile", "gpu_i_id", "metric_id"])
                .agg(pl.col("value_numeric").mean())
                .pivot(
                    values="value_numeric",
                    index=["time", "gpu_i_profile", "gpu_i_id"],
                    columns="metric_id"
                )
            )
            if not {"GPU_UTILIZATION", "TEMPERATURE"}.issubset(set(df_wide.columns)):
                return None
            df_wide = df_wide.drop_nulls(subset=["GPU_UTILIZATION", "TEMPERATURE"])
            return df_wide.to_pandas()
        else:
            # Pandas implementation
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

    @measure_performance
    def compute_tab5_wide(self, df_local, gpu_index, time_bucket='1s'):
        """Compute wide format for memory and power metrics"""
        if self._is_polars(df_local):
            # Polars implementation - handle both string and datetime columns
            if df_local.schema["time"] == pl.Utf8:
                df_local = df_local.with_columns(
                    pl.col("time").str.strptime(pl.Datetime, "%Y-%m-%d %H:%M:%S%.f", strict=False)
                )
            df_local = (
                df_local.with_columns(
                    pl.col("time").dt.truncate(time_bucket).alias("time")
                )
                .filter(pl.col("gpu_index") == float(gpu_index))
            )
            df_wide = (
                df_local.group_by(["time", "gpu_i_profile", "gpu_i_id", "metric_id"])
                .agg(pl.col("value_numeric").mean())
                .pivot(
                    values="value_numeric",
                    index=["time", "gpu_i_profile", "gpu_i_id"],
                    columns="metric_id"
                )
            )
            if not {"MEMORY_UTILIZATION", "POWER_USAGE"}.issubset(set(df_wide.columns)):
                return None
            df_wide = df_wide.drop_nulls(subset=["MEMORY_UTILIZATION", "POWER_USAGE"])
            return df_wide.to_pandas()
        else:
            # Pandas implementation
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

    @measure_performance
    def compute_tab6_heatmap(self, df_local, metric):
        """Compute heatmap data for a specific metric across GPUs and profiles"""
        if self._is_polars(df_local):
            # Polars implementation
            heatmap_df = (
                df_local.filter(pl.col("metric_id") == metric)
                .group_by(["gpu_index", "gpu_i_profile"])
                .agg(pl.col("value_numeric").mean())
            )
            return heatmap_df.to_pandas()
        else:
            # Pandas implementation
            heatmap_df = df_local[df_local['metric_id'] == metric].groupby(
                ['gpu_index', 'gpu_i_profile']
            )['value_numeric'].mean().reset_index()
            return heatmap_df

    @measure_performance
    def compute_tab7_radar(self, df_local, selected_gpu):
        """Compute radar chart data for a specific GPU"""
        if self._is_polars(df_local):
            # Polars implementation
            df_local = df_local.filter(pl.col("gpu_index") == float(selected_gpu))
            radar_df = (
                df_local.group_by(["gpu_i_profile", "metric_id"])
                .agg(pl.col("value_numeric").mean())
                .pivot(
                    values="value_numeric",
                    index="gpu_i_profile",
                    columns="metric_id"
                )
                .fill_null(0)
            )
            return radar_df.to_pandas()
        else:
            # Pandas implementation
            df_local = df_local[df_local['gpu_index'] == float(selected_gpu)]
            radar_df = df_local.groupby(['gpu_i_profile','metric_id'])['value_numeric'].mean().reset_index()
            radar_wide = radar_df.pivot(index='gpu_i_profile', columns='metric_id', values='value_numeric').fillna(0)
            return radar_wide

    @measure_performance
    def compute_tab8_box(self, df_local, metric, gpu):
        """Get raw data for box plot"""
        if self._is_polars(df_local):
            # Polars implementation
            filt = df_local.filter(
                (pl.col("metric_id") == metric) & (pl.col("gpu_index") == float(gpu))
            )
            return filt.to_pandas()
        else:
            # Pandas implementation
            filt = df_local[(df_local['metric_id'] == metric) & (df_local['gpu_index'] == float(gpu))]
            return filt