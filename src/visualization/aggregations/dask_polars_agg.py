import os
import sys
import pandas as pd
import dask.dataframe as dd
import polars as pl

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)

from src.visualization.aggregations.mig_aggregations import MigAggregations
from src.utils.decorators import measure_performance


class DaskPolarsAggregations(MigAggregations):
    """
    Aggregations class using Dask for parallelization and Polars for speed.
    """

    def _to_ddf(self, df):
        """Convert Pandas to Dask DataFrame if large."""
        if isinstance(df, dd.DataFrame):
            return df
        if len(df) > 300_000:
            return dd.from_pandas(df, npartitions=os.cpu_count() or 4)
        return df

    def _process_chunk_polars(self, pdf, func, *args, **kwargs):
        """Run aggregation using Polars on a single Pandas chunk."""
        df = pl.from_pandas(pdf)
        return func(df, *args, **kwargs).to_pandas()

    def _dask_polars_apply(self, ddf, func, *args, **kwargs):
        """Apply Polars function to each Dask partition."""
        result = ddf.map_partitions(lambda pdf: self._process_chunk_polars(pdf, func, *args, **kwargs))
        return result.compute()  # Returns Pandas DataFrame

    # --- compute functions with Time Bucket ---
    @measure_performance
    def compute_tab1_agg(self, df_local, metric, gpu, profile=None, time_bucket='5s'):
        def polars_func(df, metric, gpu, profile, time_bucket):
            df = df.with_columns(pl.col("time").cast(pl.Datetime))
            df = df.with_columns(pl.col("time").dt.truncate(time_bucket).alias("time_bucket"))
            filt = df.filter((pl.col("metric_id") == metric) & (pl.col("gpu_index") == float(gpu)))
            if profile:
                filt = filt.filter(pl.col("gpu_i_profile") == profile)
            if filt.is_empty():
                return pl.DataFrame()
            agg = (filt.groupby(["time_bucket", "instance_key"])
                        .agg(pl.mean("value_numeric").alias("value_numeric"))
                        .rename({"time_bucket": "time"}))
            return agg

        ddf = self._to_ddf(df_local)
        result = self._dask_polars_apply(ddf, polars_func, metric, gpu, profile, time_bucket)
        return result if not result.empty else None

    @measure_performance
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

        ddf = self._to_ddf(df_local)
        result = self._dask_polars_apply(ddf, polars_func)
        return result if not result.empty else None

    @measure_performance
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
            df_wide = df_wide.drop_nulls(["GPU_UTILIZATION", "TEMPERATURE"])
            return df_wide

        ddf = self._to_ddf(df_local)
        result = self._dask_polars_apply(ddf, polars_func, selected_gpu, time_bucket)
        return result if not result.empty else None

    # שאר הפונקציות (tab5, tab6, tab7, tab8) נשארות באותו קו — ניתן להמיר לאותו template:
    # define polars_func בתוך כל compute_tabX, ואז לקרוא ל _dask_polars_apply
