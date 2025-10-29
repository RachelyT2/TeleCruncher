import polars as pl
import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)
from src.visualization.aggregations.mig_aggregations import MigAggregations
from src.utils.decorators import measure_performance

class PolarsAggregations(MigAggregations):
    # --- compute functions with Time Bucket ---
    @measure_performance
    def compute_tab1_agg(self, df_local: pl.DataFrame, metric: str, gpu: float, profile: str | None = None, time_bucket: str = '5s'):
        # Ensure time column is datetime type
        if df_local['time'].dtype != pl.Datetime:
            df_local = df_local.with_columns(
                pl.col("time").cast(pl.Datetime('ns'))
            )
        
        df_local = df_local.with_columns(
            pl.col("time").dt.truncate(time_bucket).alias("time_bucket")
        )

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
        return agg


    @measure_performance
    def compute_tab2_efficiency(self, df_local: pl.DataFrame, selected_gpu: float):
        df_filtered = df_local.filter(pl.col("gpu_index") == float(selected_gpu))
        if df_filtered.is_empty():
            return None

        df_eff = (
            df_filtered.group_by(["gpu_i_profile", "gpu_i_id", "metric_id"])
            .agg(pl.col("value_numeric").mean())
            .pivot(
                values="value_numeric",
                index=["gpu_i_profile", "gpu_i_id"],
                columns="metric_id"
            )
        )

        required_cols = {"GPU_UTILIZATION", "POWER_USAGE"}
        if not required_cols.issubset(set(df_eff.columns)):
            return None

        df_eff = df_eff.with_columns(
            (pl.col("GPU_UTILIZATION") / pl.col("POWER_USAGE")).alias("efficiency")
        )
        return df_eff


    @measure_performance
    def compute_tab3_wide(self, df_local: pl.DataFrame, selected_gpu: float, time_bucket: str = '1s'):
        if df_local['time'].dtype != pl.Datetime:
            df_local = df_local.with_columns(pl.col("time").cast(pl.Datetime('ns')))

        df_filtered = (
            df_local.with_columns(pl.col("time").dt.truncate(time_bucket))
            .filter(pl.col("gpu_index") == float(selected_gpu))
        )
        if df_filtered.is_empty():
            return None

        df_wide = (
            df_filtered.group_by(["time", "gpu_i_profile", "gpu_i_id", "metric_id"])
            .agg(pl.col("value_numeric").mean())
            .pivot(
                values="value_numeric",
                index=["time", "gpu_i_profile", "gpu_i_id"],
                columns="metric_id"
            )
        )

        required_cols = {"GPU_UTILIZATION", "TEMPERATURE"}
        if not required_cols.issubset(set(df_wide.columns)):
            return None

        return df_wide.drop_nulls(subset=list(required_cols))


    @measure_performance
    def compute_tab5_wide(self, df_local: pl.DataFrame, gpu_index: float, time_bucket: str = '1s'):
        if df_local['time'].dtype != pl.Datetime:
            df_local = df_local.with_columns(pl.col("time").cast(pl.Datetime('ns')))

        df_filtered = (
            df_local.with_columns(pl.col("time").dt.truncate(time_bucket))
            .filter(pl.col("gpu_index") == float(gpu_index))
        )
        if df_filtered.is_empty():
            return None

        df_wide = (
            df_filtered.group_by(["time", "gpu_i_profile", "gpu_i_id", "metric_id"])
            .agg(pl.col("value_numeric").mean())
            .pivot(
                values="value_numeric",
                index=["time", "gpu_i_profile", "gpu_i_id"],
                columns="metric_id"
            )
        )

        required_cols = {"MEMORY_UTILIZATION", "POWER_USAGE"}
        if not required_cols.issubset(set(df_wide.columns)):
            return None

        return df_wide.drop_nulls(subset=list(required_cols))



    @measure_performance
    def compute_tab6_heatmap(self, df_local: pl.DataFrame, metric: str):
        heatmap_df = (
            df_local.filter(pl.col("metric_id") == metric)
            .group_by(["gpu_index", "gpu_i_profile"])
            .agg(pl.col("value_numeric").mean())
        )
        return heatmap_df


    @measure_performance
    def compute_tab7_radar(self, df_local: pl.DataFrame, selected_gpu: float):                
        df_filtered = df_local.filter(pl.col("gpu_index") == float(selected_gpu))
                
        if df_filtered.is_empty():
            return None
            
        radar_df = (
            df_filtered.group_by(["gpu_i_profile", "metric_id"])
            .agg(pl.col("value_numeric").mean())
            .pivot(
                values="value_numeric",
                index="gpu_i_profile",
                columns="metric_id"
            )
            .fill_null(0)
        )
        return radar_df


    @measure_performance
    def compute_tab8_box(self, df_local: pl.DataFrame, metric: str, gpu: float):
        filt = df_local.filter(
            (pl.col("metric_id") == metric) & (pl.col("gpu_index") == float(gpu))
        )
        return filt