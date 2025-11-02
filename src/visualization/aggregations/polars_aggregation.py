import polars as pl
import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)
from src.visualization.aggregations.mig_aggregations import MigAggregations
from src.utils.decorators import measure_performance_streaming, auto_streaming_wrapper


class PolarsAggregations(MigAggregations):
    """
    Aggregations implemented entirely in Polars with streaming support.
    """

    def _ensure_datetime(self, df, time_bucket=None):
        """Ensure time column is datetime in Polars and optionally create bucket"""
        time_dtype = df.schema["time"]
        
        if time_dtype == pl.Utf8:
            df = df.with_columns(
                pl.col("time").str.strptime(pl.Datetime, "%Y-%m-%d %H:%M:%S%.f", strict=False)
            )
        elif time_dtype not in [pl.Datetime, pl.Datetime("ns"), pl.Datetime("us"), pl.Datetime("ms")]:
            df = df.with_columns(pl.col("time").cast(pl.Datetime))
        
        if time_bucket:
            df = df.with_columns(
                pl.col("time").dt.truncate(time_bucket).alias("time_bucket")
            )
        
        return df

    # --- compute functions with streaming support ---
    
    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab1_agg(self, df_local, metric, gpu, profile=None, time_bucket='5s'):
        df_local = self._ensure_datetime(df_local, time_bucket)
        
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

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab2_efficiency(self, df_local, selected_gpu=None):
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

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab3_wide(self, df_local, selected_gpu, time_bucket='1s'):
        df_local = self._ensure_datetime(df_local, time_bucket)
        df_local = df_local.filter(pl.col("gpu_index") == float(selected_gpu))
        df_wide = (
            df_local.group_by(["time_bucket", "gpu_i_profile", "gpu_i_id", "metric_id"])
            .agg(pl.col("value_numeric").mean())
            .pivot(
                values="value_numeric",
                index=["time_bucket", "gpu_i_profile", "gpu_i_id"],
                columns="metric_id"
            )
        )
        if not {"GPU_UTILIZATION", "TEMPERATURE"}.issubset(set(df_wide.columns)):
            return None
        df_wide = df_wide.drop_nulls(subset=["GPU_UTILIZATION", "TEMPERATURE"])
        return df_wide.rename({"time_bucket": "time"})

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab5_wide(self, df_local, gpu_index, time_bucket='1s'):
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

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab6_heatmap(self, df_local, metric):
        heatmap_df = (
            df_local.filter(pl.col("metric_id") == metric)
            .group_by(["gpu_index", "gpu_i_profile"])
            .agg(pl.col("value_numeric").mean())
        )
        return heatmap_df.to_pandas()

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab7_radar(self, df_local, selected_gpu):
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

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab8_box(self, df_local, metric, gpu):
        filt = df_local.filter(
            (pl.col("metric_id") == metric) & (pl.col("gpu_index") == float(gpu))
        )
        return filt.to_pandas()