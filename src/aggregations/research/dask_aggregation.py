import os
import sys
import pandas as pd
import dask.dataframe as dd

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)

from src.visualization.aggregations.mig_aggregations import MigAggregations
from src.utils.decorators import measure_performance_streaming, auto_streaming_wrapper



class DaskAggregations(MigAggregations):
    """
    Aggregations class with automatic support for Pandas or Dask.
    Uses Pandas for small dataframes and Dask for large ones.
    """

    def _to_ddf(self, df):
        """Return a Dask DataFrame if df is large, else return Pandas DataFrame."""
        if isinstance(df, dd.DataFrame):
            return df
        if len(df) > 300_000:
            return dd.from_pandas(df, npartitions=os.cpu_count() or 4)
        return df

    # --- compute functions with Time Bucket ---
    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab1_agg(self, df_local, metric, gpu, profile=None, time_bucket='5s'):
        df = self._to_ddf(df_local)
        df['time'] = dd.to_datetime(df['time']) if isinstance(df, dd.DataFrame) else pd.to_datetime(df['time'])
        df['time_bucket'] = df['time'].dt.floor(time_bucket)

        filt = df[(df['metric_id'] == metric) & (df['gpu_index'] == float(gpu))]
        if profile:
            filt = filt[filt['gpu_i_profile'] == profile]
        if isinstance(filt, dd.DataFrame):
            if filt.shape[0].compute() == 0:
                return None
            agg = (
                filt.groupby(['time_bucket', 'instance_key'])['value_numeric']
                .mean()
                .reset_index()
                .rename(columns={'time_bucket': 'time'})
            ).compute()
        else:
            if filt.empty:
                return None
            agg = (
                filt.groupby(['time_bucket', 'instance_key'])['value_numeric']
                .mean()
                .reset_index()
                .rename(columns={'time_bucket': 'time'})
            )
        return agg

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab2_efficiency(self, df_local, selected_gpu):
        df = self._to_ddf(df_local)
        pivot = df.pivot_table(
            index=['gpu_i_profile', 'gpu_i_id'],
            values='value_numeric',
            columns='metric_id',
            aggfunc='mean',
        ).reset_index()

        if isinstance(pivot, dd.DataFrame):
            pivot = pivot.compute()

        if 'GPU_UTILIZATION' not in pivot.columns or 'POWER_USAGE' not in pivot.columns:
            return None

        pivot['efficiency'] = pivot['GPU_UTILIZATION'] / pivot['POWER_USAGE']
        return pivot

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab3_wide(self, df_local, selected_gpu, time_bucket='1s'):
        df = self._to_ddf(df_local)
        df['time'] = dd.to_datetime(df['time']) if isinstance(df, dd.DataFrame) else pd.to_datetime(df['time'])
        df['time'] = df['time'].dt.floor(time_bucket)
        df = df[df['gpu_index'] == float(selected_gpu)]

        df_wide = df.pivot_table(
            index=['time', 'gpu_i_profile', 'gpu_i_id'],
            columns='metric_id',
            values='value_numeric',
            aggfunc='mean'
        ).reset_index()

        if isinstance(df_wide, dd.DataFrame):
            df_wide = df_wide.compute()

        if not {'GPU_UTILIZATION', 'TEMPERATURE'}.issubset(df_wide.columns):
            return None

        df_wide = df_wide.dropna(subset=['GPU_UTILIZATION', 'TEMPERATURE'])
        return df_wide

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab5_wide(self, df_local, gpu_index, time_bucket='1s'):
        df = self._to_ddf(df_local)
        df['time'] = dd.to_datetime(df['time']) if isinstance(df, dd.DataFrame) else pd.to_datetime(df['time'])
        df['time'] = df['time'].dt.floor(time_bucket)
        df = df[df['gpu_index'] == float(gpu_index)]

        df_wide = df.pivot_table(
            index=['time', 'gpu_i_profile', 'gpu_i_id'],
            columns='metric_id',
            values='value_numeric',
            aggfunc='mean'
        ).reset_index()

        if isinstance(df_wide, dd.DataFrame):
            df_wide = df_wide.compute()

        if not {'MEMORY_UTILIZATION', 'POWER_USAGE'}.issubset(df_wide.columns):
            return None

        df_wide = df_wide.dropna(subset=['MEMORY_UTILIZATION', 'POWER_USAGE'])
        return df_wide

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab6_heatmap(self, df_local, metric):
        df = self._to_ddf(df_local)
        filt = df[df['metric_id'] == metric]
        result = filt.groupby(['gpu_index', 'gpu_i_profile'])['value_numeric'].mean().reset_index()
        return result.compute() if isinstance(result, dd.DataFrame) else result

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab7_radar(self, df_local, selected_gpu):
        df = self._to_ddf(df_local)
        df = df[df['gpu_index'] == float(selected_gpu)]
        grouped = df.groupby(['gpu_i_profile', 'metric_id'])['value_numeric'].mean().reset_index()

        if isinstance(grouped, dd.DataFrame):
            grouped = grouped.compute()

        radar_wide = grouped.pivot(index='gpu_i_profile', columns='metric_id', values='value_numeric').fillna(0)
        return radar_wide

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab8_box(self, df_local, metric, gpu):
        df = self._to_ddf(df_local)
        filt = df[(df['metric_id'] == metric) & (df['gpu_index'] == float(gpu))]
        return filt.compute() if isinstance(filt, dd.DataFrame) else filt
