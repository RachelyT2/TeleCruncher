import pandas as pd
import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)
from src.visualization.aggregations.mig_aggregations import MigAggregations
from src.utils.decorators import measure_performance_streaming, auto_streaming_wrapper


class SimpleImprovedAggregations(MigAggregations):

    def _prepare_df(self, df_local, time_bucket=None):
        """
        Efficiently process data to DataFrame:
        - Convert to datetime only if needed
        - Create time_bucket if needed
        - Convert categorical columns to 'category' dtype
        """
        # convert time only if needed
        if 'time' in df_local.columns and not pd.api.types.is_datetime64_any_dtype(df_local['time']):
            df_local = df_local.copy()
            df_local['time'] = pd.to_datetime(df_local['time'])

        # add bucket if needed
        if time_bucket:
            if 'time' not in df_local.columns:
                raise ValueError("Missing 'time' column for time_bucket generation")
            # Create bucket on minimal copy only
            if 'time_bucket' not in df_local.columns or df_local['time_bucket'].dtype != 'datetime64[ns]':
                df_local = df_local.copy()
                df_local['time_bucket'] = df_local['time'].dt.floor(time_bucket)

        # Convert repeated columns to categories (accelerates groupby and pivot)
        for col in ['metric_id', 'gpu_i_profile', 'gpu_i_id']:
            if col in df_local.columns and df_local[col].dtype == 'object':
                df_local[col] = df_local[col].astype('category')

        return df_local

    # --- compute functions with Time Bucket ---

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab1_agg(self, df_local, metric, gpu, profile=None, time_bucket='5s'):
        df_local = self._prepare_df(df_local, time_bucket)
        filt = df_local[(df_local['metric_id'] == metric) & (df_local['gpu_index'] == float(gpu))]

        if profile:
            filt = filt[filt['gpu_i_profile'] == profile]

        if filt.empty:
            return None

        agg = (
            filt.groupby(['time_bucket', 'instance_key'], observed=True)['value_numeric']
            .mean()
            .reset_index()
            .rename(columns={'time_bucket': 'time'})
        )
        return agg

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab2_efficiency(self, df_local, selected_gpu):
        df_local = self._prepare_df(df_local)
        df_eff = (
            df_local.pivot_table(
                index=['gpu_i_profile', 'gpu_i_id'],
                values=['value_numeric'],
                columns=['metric_id'],
                aggfunc='mean',
                observed=True,
            )
            .reset_index()
        )

        metric_cols = df_eff.columns.get_level_values(1)
        if 'GPU_UTILIZATION' not in metric_cols or 'POWER_USAGE' not in metric_cols:
            return None

        df_eff.columns = ['gpu_i_profile', 'gpu_i_id'] + [c[1] for c in df_eff.columns[2:]]
        df_eff['efficiency'] = df_eff['GPU_UTILIZATION'] / df_eff['POWER_USAGE']
        return df_eff

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab3_wide(self, df_local, selected_gpu, time_bucket='1s'):
        df_local = self._prepare_df(df_local, time_bucket)
        df_local = df_local[df_local['gpu_index'] == float(selected_gpu)]

        df_wide = (
            df_local.pivot_table(
                index=['time', 'gpu_i_profile', 'gpu_i_id'],
                columns='metric_id',
                values='value_numeric',
                aggfunc='mean',
                observed=True,
            )
            .reset_index()
        )

        if not {'GPU_UTILIZATION', 'TEMPERATURE'}.issubset(df_wide.columns):
            return None

        return df_wide.dropna(subset=['GPU_UTILIZATION', 'TEMPERATURE'])

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab5_wide(self, df_local, gpu_index, time_bucket='1s'):
        df_local = self._prepare_df(df_local, time_bucket)
        df_local = df_local[df_local['gpu_index'] == float(gpu_index)]

        df_wide = (
            df_local.pivot_table(
                index=['time', 'gpu_i_profile', 'gpu_i_id'],
                columns='metric_id',
                values='value_numeric',
                aggfunc='mean',
                observed=True,
            )
            .reset_index()
        )

        if not {'MEMORY_UTILIZATION', 'POWER_USAGE'}.issubset(df_wide.columns):
            return None

        return df_wide.dropna(subset=['MEMORY_UTILIZATION', 'POWER_USAGE'])

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab6_heatmap(self, df_local, metric):
        df_local = self._prepare_df(df_local)
        heatmap_df = (
            df_local[df_local['metric_id'] == metric]
            .groupby(['gpu_index', 'gpu_i_profile'], observed=True)['value_numeric']
            .mean()
            .reset_index()
        )
        return heatmap_df

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab7_radar(self, df_local, selected_gpu):
        df_local = self._prepare_df(df_local)
        df_local = df_local[df_local['gpu_index'] == float(selected_gpu)]

        radar_df = (
            df_local.groupby(['gpu_i_profile', 'metric_id'], observed=True)['value_numeric']
            .mean()
            .reset_index()
        )

        radar_wide = (
            radar_df.pivot(index='gpu_i_profile', columns='metric_id', values='value_numeric')
            .fillna(0)
        )
        return radar_wide

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab8_box(self, df_local, metric, gpu):
        df_local = self._prepare_df(df_local)
        filt = df_local[
            (df_local['metric_id'] == metric)
            & (df_local['gpu_index'] == float(gpu))
        ]
        return filt
