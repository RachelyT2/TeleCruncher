import os
import sys
import polars as pl
import dask
from dask import delayed, compute

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)

from src.visualization.aggregations.mig_aggregations import MigAggregations
from src.utils.decorators import measure_performance_streaming, auto_streaming_wrapper



class DaskPolarsAggregations(MigAggregations):
    """
    Aggregations class using Dask for parallelization and Polars for speed (no Pandas).
    """

    def _chunk_polars(self, df: pl.DataFrame, chunksize: int = 300_000):
        """Yield chunks of a Polars DataFrame."""
        n = df.height
        for i in range(0, n, chunksize):
            yield df[i:i + chunksize]

    def _dask_polars_apply(self, df: pl.DataFrame, func, *args, **kwargs):
        """
        Apply Polars function in parallel using Dask delayed.
        Returns a combined Polars DataFrame.
        """
        delayed_results = [delayed(func)(chunk, *args, **kwargs) for chunk in self._chunk_polars(df)]
        computed = compute(*delayed_results)
        # Combine Polars DataFrames
        return pl.concat(computed, rechunk=True) if computed else pl.DataFrame()

    # --- compute functions with Time Bucket ---
    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab1_agg(self, df_local, metric, gpu, profile=None, time_bucket='5s'):
        def polars_func(df, metric, gpu, profile, time_bucket):
            df = df.with_columns(pl.col("time").cast(pl.Datetime))
            df = df.with_columns(pl.col("time").dt.truncate(time_bucket).alias("time_bucket"))
            filt = df.filter((pl.col("metric_id") == metric) & (pl.col("gpu_index") == float(gpu)))
            if profile:
                filt = filt.filter(pl.col("gpu_i_profile") == profile)
            if filt.is_empty():
                return pl.DataFrame()
            agg = (filt.group_by(["time_bucket", "instance_key"])
                        .agg(pl.mean("value_numeric").alias("value_numeric"))
                        .rename({"time_bucket": "time"}))
            return agg

        result = self._dask_polars_apply(df_local, polars_func, metric, gpu, profile, time_bucket)
        return result if not result.is_empty() else None

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab2_efficiency(self, df_local, selected_gpu):
        def polars_func(df):
            df_wide = df.pivot(
                values="value_numeric",
                index=["gpu_i_profile", "gpu_i_id"],
                columns="metric_id",
                aggregate_function="mean"
            )
            if "GPU_UTILIZATION" not in df_wide.columns or "POWER_USAGE" not in df_wide.columns:
                return pl.DataFrame()
            df_wide = df_wide.with_columns((pl.col("GPU_UTILIZATION") / pl.col("POWER_USAGE")).alias("efficiency"))
            return df_wide

        result = self._dask_polars_apply(df_local, polars_func)
        return result if not result.is_empty() else None


    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab3_wide(self, df_local, selected_gpu, time_bucket='1s'):
        def polars_func(df, selected_gpu, time_bucket):
            df = df.with_columns(pl.col("time").cast(pl.Datetime))
            df = df.with_columns(pl.col("time").dt.truncate(time_bucket).alias("time"))
            df = df.filter(pl.col("gpu_index") == float(selected_gpu))
            df_wide = df.pivot(
                values="value_numeric",
                index=["time", "gpu_i_profile", "gpu_i_id"],
                columns="metric_id",
                aggregate_function="mean"
            )
            required_cols = {"GPU_UTILIZATION", "TEMPERATURE"}
            if not required_cols.issubset(set(df_wide.columns)):
                return pl.DataFrame()
            df_wide = df_wide.drop_nulls(list(required_cols))
            return df_wide

        result = self._dask_polars_apply(df_local, polars_func, selected_gpu, time_bucket)
        return result if not result.is_empty() else None

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab5_wide(self, df_local, gpu_index, time_bucket='1s'):
        def polars_func(df, gpu_index, time_bucket):
            df = df.with_columns(pl.col("time").cast(pl.Datetime))
            df = df.with_columns(pl.col("time").dt.truncate(time_bucket).alias("time"))
            df = df.filter(pl.col("gpu_index") == float(gpu_index))
            df_wide = df.pivot(
                values="value_numeric",
                index=["time", "gpu_i_profile", "gpu_i_id"],
                columns="metric_id",
                aggregate_function="mean"
            )
            required_cols = {"MEMORY_UTILIZATION", "POWER_USAGE"}
            if not required_cols.issubset(set(df_wide.columns)):
                return pl.DataFrame()
            df_wide = df_wide.drop_nulls(list(required_cols))
            return df_wide

        result = self._dask_polars_apply(df_local, polars_func, gpu_index, time_bucket)
        return result if not result.is_empty() else None

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab6_heatmap(self, df_local, metric):
        def polars_func(df, metric):
            filt = df.filter(pl.col("metric_id") == metric)
            agg = filt.group_by(["gpu_index", "gpu_i_profile"]).agg(pl.mean("value_numeric").alias("value_numeric"))
            return agg

        result = self._dask_polars_apply(df_local, polars_func, metric)
        return result if not result.is_empty() else None

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab7_radar(self, df_local, selected_gpu):
        def polars_func(df, selected_gpu):
            df = df.filter(pl.col("gpu_index") == float(selected_gpu))
            radar = df.group_by(["gpu_i_profile", "metric_id"]).agg(pl.mean("value_numeric").alias("value_numeric"))
            return radar.pivot(index="gpu_i_profile", columns="metric_id", values="value_numeric").fill_null(0)

        result = self._dask_polars_apply(df_local, polars_func, selected_gpu)
        return result if not result.is_empty() else None

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab8_box(self, df_local, metric, gpu):
        def polars_func(df, metric, gpu):
            return df.filter((pl.col("metric_id") == metric) & (pl.col("gpu_index") == float(gpu)))

        result = self._dask_polars_apply(df_local, polars_func, metric, gpu)
        return result if not result.is_empty() else None
