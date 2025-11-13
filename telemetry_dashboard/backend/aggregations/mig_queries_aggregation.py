import os
import sys
import pandas as pd
from telemetry_dashboard.backend.aggregations.research.mig_aggregations import MigAggregations
# from src.utils.decorators import measure_performance_streaming, auto_streaming_wrapper  # COMMENTED OUT
from telemetry_dashboard.backend.core.db_connector import InfluxDBConnector as InfluxReader
from telemetry_dashboard.backend.config import get_columns


class MigQueriesAggregation(MigAggregations):
    """
    Aggregations fetched directly from InfluxDB 3 instead of local DataFrame.
    Each function queries InfluxDB and returns a pandas DataFrame.
    All processing is done in SQL queries.
    """

    def __init__(self):
        super().__init__()
        self.reader = InfluxReader()

    def get_available_metrics(self):
        query = """
        SELECT DISTINCT metric_id
        FROM gpu_mig_telemetry_v1
        WHERE metric_id IS NOT NULL
        ORDER BY metric_id ASC
        """
        df = self.reader.query(query)
        if df is None or df.empty:
            return []
        return sorted(df['metric_id'].dropna().astype(str).tolist())

    def get_available_gpus(self):
        query = """
        SELECT DISTINCT gpu_index
        FROM gpu_mig_telemetry_v1
        WHERE gpu_index IS NOT NULL
        ORDER BY gpu_index ASC
        """
        df = self.reader.query(query)
        if df is None or df.empty:
            return []
        return sorted(df['gpu_index'].dropna().astype(str).tolist())

    def get_available_profiles(self):
        query = """
        SELECT DISTINCT gpu_i_profile
        FROM gpu_mig_telemetry_v1
        WHERE gpu_i_profile IS NOT NULL
        ORDER BY gpu_i_profile ASC
        """
        df = self.reader.query(query)
        if df is None or df.empty:
            return []
        return sorted(df['gpu_i_profile'].dropna().astype(str).tolist())

    def _unwrap_table(self, table_name: list[str]) -> str:
        if not table_name:
            return "gpu_mig_telemetry_v1"
        return table_name[0]

    # 1. Tab1: Time-Bucketed Aggregation
    # @measure_performance_streaming  # REMOVED
    # @auto_streaming_wrapper  # REMOVED
    def compute_tab1_agg(self, table: list[str], start_time, end_time, selected: dict, time_bucket = '1s'):
        """
        Equivalent to:
        - Filter by metric and GPU
        - Optional filter by profile
        - Group by time bucket and instance_key
        - Compute mean of value_numeric
        """
        table = self._unwrap_table(table)
        profile_filter = f"AND gpu_i_profile = '{selected['profile']}'" if 'profile' in selected else ""
        query = f"""
        SELECT
            date_bin('{time_bucket}', {get_columns(table,'time')}) AS time,
            {get_columns(table,'gpu_i_profile')} || '_id_' || {get_columns(table,'gpu_i_id')} AS instance_key,
            AVG(CAST({get_columns(table,'value_bits')} AS FLOAT)) AS value_numeric
        FROM {table}
        WHERE {get_columns(table,'metric_id')} = '{selected['metric']}'
          AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}
                AND {get_columns(table, 'time')} >= '{start_time}'
                AND {get_columns(table, 'time')} <= '{end_time}'
          {profile_filter}
        GROUP BY time, {get_columns(table,'gpu_i_profile')}, {get_columns(table,'gpu_i_id')}
        ORDER BY time ASC
        """
        return self.reader.query(query)

    # 2. Tab2: Efficiency (GPU Util / Power)
    # @measure_performance_streaming  # REMOVED
    # @auto_streaming_wrapper  # REMOVED
    def compute_tab2_efficiency(self, table, start_time, end_time, selected: dict, time_bucket = '1s'):
        table = self._unwrap_table(table)
        gpu_filter = (
            f"{get_columns(table,'gpu_index')} IN ({','.join(map(str, selected['selected_gpu']))})"
            if isinstance(selected['selected_gpu'], (list, tuple, set))
            else f"{get_columns(table,'gpu_index')} = {int(selected['selected_gpu'])}"
        )

        vb = get_columns(table, 'value_bits')

        query = f"""
        SELECT
            {get_columns(table,'gpu_i_profile')} AS gpu_i_profile,
            {get_columns(table,'gpu_i_id')} AS gpu_i_id,
            AVG(CASE WHEN {get_columns(table,'metric_id')} = 'GPU_UTILIZATION' THEN CAST({vb} AS FLOAT) END) AS GPU_UTILIZATION,
            AVG(CASE WHEN {get_columns(table,'metric_id')} = 'POWER_USAGE' THEN CAST({vb} AS FLOAT) END) AS POWER_USAGE,
            AVG(CASE WHEN {get_columns(table,'metric_id')} = 'GPU_UTILIZATION' THEN CAST({vb} AS FLOAT) END) /
            NULLIF(AVG(CASE WHEN {get_columns(table,'metric_id')} = 'POWER_USAGE' THEN CAST({vb} AS FLOAT) END), 0) AS efficiency
        FROM {table}
        WHERE {gpu_filter}
        AND {get_columns(table,'metric_id')} IN ('GPU_UTILIZATION', 'POWER_USAGE')
        AND {get_columns(table, 'time')} >= '{start_time}'
        AND {get_columns(table, 'time')} <= '{end_time}'
        GROUP BY {get_columns(table,'gpu_i_profile')}, {get_columns(table,'gpu_i_id')}
        HAVING AVG(CASE WHEN {get_columns(table,'metric_id')} = 'GPU_UTILIZATION' THEN CAST({vb} AS FLOAT) END) IS NOT NULL
        AND AVG(CASE WHEN {get_columns(table,'metric_id')} = 'POWER_USAGE' THEN CAST({vb} AS FLOAT) END) IS NOT NULL
        """
        return self.reader.query(query)

    # 3. Tab3: Wide format (GPU_UTIL + TEMPERATURE)
    # @measure_performance_streaming  # REMOVED
    # @auto_streaming_wrapper  # REMOVED
    def compute_tab3_wide(self, table, start_time, end_time, selected: dict, time_bucket = '1s'):
        """
        Equivalent to:
        - Filter by GPU
        - Floor time to bucket
        - Pivot by metric_id to get GPU_UTILIZATION and TEMPERATURE
        - Drop rows with NULL values (using HAVING in SQL)
        """
        table = self._unwrap_table(table)
        query = f"""
        SELECT
            time_bucket,
            gpu_i_profile,
            gpu_i_id,
            GPU_UTILIZATION,
            TEMPERATURE
        FROM (
            SELECT
                date_bin('{time_bucket}', {get_columns(table,'time')}) AS time_bucket,
                {get_columns(table,'gpu_i_profile')} AS gpu_i_profile,
                {get_columns(table,'gpu_i_id')} AS gpu_i_id,
                AVG(CASE WHEN {get_columns(table,'metric_id')} = 'GPU_UTILIZATION' THEN CAST( {get_columns(table, 'value_bits')} AS FLOAT) END) AS GPU_UTILIZATION,
                AVG(CASE WHEN {get_columns(table,'metric_id')} = 'TEMPERATURE' THEN CAST( {get_columns(table, 'value_bits')} AS FLOAT) END) AS TEMPERATURE
            FROM {table}
            WHERE {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}
            AND {get_columns(table,'metric_id')} IN ('GPU_UTILIZATION', 'TEMPERATURE')
            AND {get_columns(table, 'time')} >= '{start_time}'
            AND {get_columns(table, 'time')} <= '{end_time}'
            GROUP BY time_bucket, gpu_i_profile, gpu_i_id
        ) AS sub
        WHERE GPU_UTILIZATION IS NOT NULL
        AND TEMPERATURE IS NOT NULL
        ORDER BY time_bucket ASC;
        """
        return self.reader.query(query)

    # 4. Tab5: Wide format (MEMORY_UTIL + POWER_USAGE)
    # @measure_performance_streaming  # REMOVED
    # @auto_streaming_wrapper  # REMOVED
    def compute_tab4_wide(self, table, start_time, end_time, selected: dict, time_bucket = '1s'):
        """
        Compute wide format for memory and power metrics directly in the query:
        - Filter by GPU
        - Bucket time
        - Pivot by metric_id (MEMORY_UTILIZATION, POWER_USAGE)
        - Drop rows with NULLs
        """
        table = self._unwrap_table(table)
        query = f"""
        SELECT
            time_bucket,
            gpu_i_profile,
            gpu_i_id,
            MEMORY_UTILIZATION,
            POWER_USAGE
        FROM (
            SELECT
                date_bin('{time_bucket}', {get_columns(table, 'time')}) AS time_bucket,
                {get_columns(table, 'gpu_i_profile')} AS gpu_i_profile,
                {get_columns(table, 'gpu_i_id')} AS gpu_i_id,
                AVG(CASE WHEN {get_columns(table, 'metric_id')} = 'MEMORY_UTILIZATION' THEN CAST( {get_columns(table, 'value_bits')} AS FLOAT) END) AS MEMORY_UTILIZATION,
                AVG(CASE WHEN {get_columns(table, 'metric_id')} = 'POWER_USAGE' THEN CAST( {get_columns(table, 'value_bits')} AS FLOAT) END) AS POWER_USAGE
            FROM {table}
            WHERE {get_columns(table, 'gpu_index')} = {int(selected['gpu_index'])}
            AND {get_columns(table, 'metric_id')} IN ('MEMORY_UTILIZATION', 'POWER_USAGE')
            AND {get_columns(table, 'time')} >= '{start_time}'
            AND {get_columns(table, 'time')} <= '{end_time}'
            GROUP BY time_bucket, gpu_i_profile, gpu_i_id
        ) AS sub
        WHERE MEMORY_UTILIZATION IS NOT NULL
        AND POWER_USAGE IS NOT NULL
        ORDER BY time_bucket ASC;
        """

        return self.reader.query(query)

    # 5. Tab6: Heatmap
    # @measure_performance_streaming  # REMOVED
    # @auto_streaming_wrapper  # REMOVED
    def compute_tab5_heatmap(self, table,  start_time, end_time, selected: dict, time_bucket = '1s'):
        """
        Equivalent to:
        - Filter by metric
        - Group by GPU and profile
        - Compute mean value
        """
        table = self._unwrap_table(table)
        query = f"""
        SELECT
            {get_columns(table, 'gpu_index')} AS gpu_index,
            {get_columns(table, 'gpu_i_profile')} AS gpu_i_profile,
            AVG(CAST( {get_columns(table, 'value_bits')} AS FLOAT)) AS value_numeric
        FROM {table}
        WHERE {get_columns(table, 'metric_id')} = '{selected['metric']}'
        AND {get_columns(table, 'time')} >= '{start_time}'
        AND {get_columns(table, 'time')} <= '{end_time}'
        GROUP BY gpu_index, gpu_i_profile
        ORDER BY gpu_index, gpu_i_profile
        """
        return self.reader.query(query)

    # 6. Tab7: Radar chart
    # @measure_performance_streaming  # REMOVED
    # @auto_streaming_wrapper  # REMOVED
    def compute_tab6_radar(self, table,  start_time, end_time, selected: dict, time_bucket = '1s'):
        """
        Equivalent to:
        - Filter by GPU
        - Group by profile and metric
        - Pivot to get all metrics per profile
        - Fill NULL with 0
        """
        table = self._unwrap_table(table)
        query = f"""
        SELECT
            {get_columns(table, 'gpu_i_profile')} AS gpu_i_profile,
            AVG(CASE WHEN {get_columns(table, 'metric_id')} = 'GPU_UTILIZATION' THEN CAST( {get_columns(table, 'value_bits')} AS FLOAT) ELSE 0 END) AS GPU_UTILIZATION,
            AVG(CASE WHEN {get_columns(table, 'metric_id')} = 'POWER_USAGE' THEN CAST( {get_columns(table, 'value_bits')} AS FLOAT) ELSE 0 END) AS POWER_USAGE,
            AVG(CASE WHEN {get_columns(table, 'metric_id')} = 'TEMPERATURE' THEN CAST( {get_columns(table, 'value_bits')} AS FLOAT) ELSE 0 END) AS TEMPERATURE,
            AVG(CASE WHEN {get_columns(table, 'metric_id')} = 'MEMORY_UTILIZATION' THEN CAST( {get_columns(table, 'value_bits')} AS FLOAT) ELSE 0 END) AS MEMORY_UTILIZATION
        FROM {table}
        WHERE {get_columns(table, 'gpu_index')} = {int(selected['selected_gpu'])}
        AND {get_columns(table, 'time')} >= '{start_time}'
        AND {get_columns(table, 'time')} <= '{end_time}'
        GROUP BY gpu_i_profile
        """
        df = self.reader.query(query)
        # Set gpu_i_profile as index for radar chart compatibility
        if not df.empty and 'gpu_i_profile' in df.columns:
            df = df.set_index('gpu_i_profile')
        return df

    # 7. Tab8: Box plot raw data
    # @measure_performance_streaming  # REMOVED
    # @auto_streaming_wrapper  # REMOVED
    def compute_tab7_box(self, table,  start_time, end_time, selected: dict, time_bucket = '1s'):
        """
        Equivalent to:
        - Filter by metric and GPU
        - Return all raw values (no aggregation)
        """
        table = self._unwrap_table(table)
        query = f"""
        SELECT
            {get_columns(table, 'gpu_index')} AS gpu_index,
            {get_columns(table, 'gpu_i_profile')} AS gpu_i_profile,
            {get_columns(table, 'gpu_i_id')} AS gpu_i_id,
            CAST( {get_columns(table, 'value_bits')} AS FLOAT) AS value_numeric,
            {get_columns(table, 'metric_id')} AS metric_id,
            {get_columns(table, 'time')} AS time,
            gpu_i_profile || '_id_' || gpu_i_id AS instance_key
        FROM {table}
        WHERE {get_columns(table, 'metric_id')} = '{selected['metric']}'
          AND {get_columns(table, 'gpu_index')} = {int(selected['gpu'])}
        AND {get_columns(table, 'time')} >= '{start_time}'
        AND {get_columns(table, 'time')} <= '{end_time}'
        ORDER BY time ASC
        """
        return self.reader.query(query)