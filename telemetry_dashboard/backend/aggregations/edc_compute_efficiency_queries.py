import os
import sys
import pandas as pd
from datetime import datetime

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.append(BASE_DIR)

from telemetry_dashboard.backend.core.db_connector import InfluxDBConnector as InfluxReader
from telemetry_dashboard.backend.config import get_columns

TIME_BUCKET = '1s'


class EdcComputeEfficiencyQueries:
    """
    Analyze relationship between GPU EDC errors and compute efficiency metrics.
    Provides queries for various visualizations showing correlations between
    error patterns and GPU utilization/performance.
    """

    def __init__(self):
        self.reader = InfluxReader()

    def _safe_query(self, query: str) -> pd.DataFrame:
        """Execute query with error handling"""
        df = self.reader.query(query)
        if df is None:
            return pd.DataFrame()
        return df

    def get_available_gpus(self):
        """Get list of available GPU indices from both tables"""
        query = """
        SELECT DISTINCT gpu_index
        FROM gpu_edc_telemetry_v1
        WHERE gpu_index IS NOT NULL
        ORDER BY gpu_index ASC
        """
        df = self._safe_query(query)
        if df.empty:
            # Fallback to compute efficiency table
            query2 = """
            SELECT DISTINCT gpu_index
            FROM gpu_compute_efficiency_v1
            WHERE gpu_index IS NOT NULL
            ORDER BY gpu_index ASC
            """
            df = self._safe_query(query2)
        
        return sorted(df['gpu_index'].dropna().astype(str).tolist()) if not df.empty else []

    def compute_gpu_edc_time_series(self,
                                    tables: list[str],
                                    start_time: str,
                                    end_time: str,
                                    selected: dict,
                                    time_bucket=TIME_BUCKET):
        """
        Time series overlay: GPU utilization + error counts over time
        Returns: timestamp_ns, GPU_UTILIZATION_PCT, error_count, error_severity
        """
        edc_table = tables[0] if len(tables) > 0 else "gpu_edc_telemetry_v1"
        compute_table = tables[1] if len(tables) > 1 else "gpu_compute_efficiency_v1"

        query = f"""
        WITH edc_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(edc_table, 'time')}) AS time_bucket,
                {get_columns(edc_table, 'gpu_index')},
                SUM({get_columns(edc_table, 'error_count')}) AS error_count,
                MAX(CASE 
                    WHEN {get_columns(edc_table, 'error_severity')} = 'FATAL' THEN 4
                    WHEN {get_columns(edc_table, 'error_severity')} = 'UNCORRECTABLE' THEN 3
                    WHEN {get_columns(edc_table, 'error_severity')} = 'WARNING' THEN 2
                    ELSE 1
                END) AS error_severity
            FROM {edc_table}
            WHERE {get_columns(edc_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(edc_table, 'time')} >= '{start_time}'
              AND {get_columns(edc_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket, {get_columns(edc_table, 'gpu_index')}
        ),
        compute_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(compute_table, 'time')}) AS time_bucket,
                {get_columns(compute_table, 'gpu_index')},
                AVG(CASE WHEN {get_columns(compute_table, 'metric_id')} = 'GPU_UTILIZATION_PCT'
                    THEN {get_columns(compute_table, 'value_float')} END) AS GPU_UTILIZATION_PCT,
                AVG(CASE WHEN {get_columns(compute_table, 'metric_id')} = 'WARP_EXECUTION_EFFICIENCY_PCT'
                    THEN {get_columns(compute_table, 'value_float')} END) AS WARP_EXECUTION_EFFICIENCY_PCT
            FROM {compute_table}
            WHERE {get_columns(compute_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(compute_table, 'time')} >= '{start_time}'
              AND {get_columns(compute_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket, {get_columns(compute_table, 'gpu_index')}
        )
        SELECT
            compute_agg.time_bucket AS timestamp_ns,
            compute_agg.GPU_UTILIZATION_PCT,
            compute_agg.WARP_EXECUTION_EFFICIENCY_PCT,
            COALESCE(edc_agg.error_count, 0) AS error_count,
            edc_agg.error_severity
        FROM compute_agg
        LEFT JOIN edc_agg
            ON compute_agg.time_bucket = edc_agg.time_bucket
        ORDER BY timestamp_ns ASC
        """
        
        return self._safe_query(query)

    def compute_gpu_edc_scatter(self,
                               tables: list[str],
                               start_time: str,
                               end_time: str,
                               selected: dict,
                               time_bucket=TIME_BUCKET):
        """
        Scatter plot: GPU utilization vs error count
        Returns: GPU_UTILIZATION_PCT, error_count, error_severity, WARP_EXECUTION_EFFICIENCY_PCT
        """
        edc_table = tables[0] if len(tables) > 0 else "gpu_edc_telemetry_v1"
        compute_table = tables[1] if len(tables) > 1 else "gpu_compute_efficiency_v1"

        query = f"""
        WITH edc_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(edc_table, 'time')}) AS time_bucket,
                SUM({get_columns(edc_table, 'error_count')}) AS error_count,
                MAX(CASE 
                    WHEN {get_columns(edc_table, 'error_severity')} = 'FATAL' THEN 4
                    WHEN {get_columns(edc_table, 'error_severity')} = 'UNCORRECTABLE' THEN 3
                    WHEN {get_columns(edc_table, 'error_severity')} = 'WARNING' THEN 2
                    ELSE 1
                END) AS error_severity
            FROM {edc_table}
            WHERE {get_columns(edc_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(edc_table, 'time')} >= '{start_time}'
              AND {get_columns(edc_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket
        ),
        compute_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(compute_table, 'time')}) AS time_bucket,
                AVG(CASE WHEN {get_columns(compute_table, 'metric_id')} = 'GPU_UTILIZATION_PCT'
                    THEN {get_columns(compute_table, 'value_float')} END) AS GPU_UTILIZATION_PCT,
                AVG(CASE WHEN {get_columns(compute_table, 'metric_id')} = 'WARP_EXECUTION_EFFICIENCY_PCT'
                    THEN {get_columns(compute_table, 'value_float')} END) AS WARP_EXECUTION_EFFICIENCY_PCT
            FROM {compute_table}
            WHERE {get_columns(compute_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(compute_table, 'time')} >= '{start_time}'
              AND {get_columns(compute_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket
        )
        SELECT
            compute_agg.time_bucket AS time,
            compute_agg.GPU_UTILIZATION_PCT,
            compute_agg.WARP_EXECUTION_EFFICIENCY_PCT,
            COALESCE(edc_agg.error_count, 0) AS error_count,
            edc_agg.error_severity
        FROM compute_agg
        LEFT JOIN edc_agg
            ON compute_agg.time_bucket = edc_agg.time_bucket
        WHERE compute_agg.GPU_UTILIZATION_PCT IS NOT NULL
        ORDER BY time ASC
        """
        
        return self._safe_query(query)

    def compute_gpu_edc_box_violin(self,
                                   tables: list[str],
                                   start_time: str,
                                   end_time: str,
                                   selected: dict,
                                   time_bucket=TIME_BUCKET):
        """
        Box/Violin plot: Error distribution by utilization ranges
        Returns: util_bucket, error_count
        """
        edc_table = tables[0] if len(tables) > 0 else "gpu_edc_telemetry_v1"
        compute_table = tables[1] if len(tables) > 1 else "gpu_compute_efficiency_v1"

        query = f"""
        WITH edc_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(edc_table, 'time')}) AS time_bucket,
                SUM({get_columns(edc_table, 'error_count')}) AS error_count
            FROM {edc_table}
            WHERE {get_columns(edc_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(edc_table, 'time')} >= '{start_time}'
              AND {get_columns(edc_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket
        ),
        compute_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(compute_table, 'time')}) AS time_bucket,
                AVG(CASE WHEN {get_columns(compute_table, 'metric_id')} = 'GPU_UTILIZATION_PCT'
                    THEN {get_columns(compute_table, 'value_float')} END) AS GPU_UTILIZATION_PCT
            FROM {compute_table}
            WHERE {get_columns(compute_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(compute_table, 'time')} >= '{start_time}'
              AND {get_columns(compute_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket
        )
        SELECT
            CASE 
                WHEN compute_agg.GPU_UTILIZATION_PCT < 25 THEN '0-25%'
                WHEN compute_agg.GPU_UTILIZATION_PCT < 50 THEN '25-50%'
                WHEN compute_agg.GPU_UTILIZATION_PCT < 75 THEN '50-75%'
                ELSE '75-100%'
            END AS util_bucket,
            COALESCE(edc_agg.error_count, 0) AS error_count
        FROM compute_agg
        LEFT JOIN edc_agg
            ON compute_agg.time_bucket = edc_agg.time_bucket
        WHERE compute_agg.GPU_UTILIZATION_PCT IS NOT NULL
        """
        
        return self._safe_query(query)

    def compute_gpu_edc_heatmap(self,
                               tables: list[str],
                               start_time: str,
                               end_time: str,
                               selected: dict,
                               time_bucket=TIME_BUCKET):
        """
        Heatmap: Utilization vs Warp Efficiency colored by error rate
        Returns: util_bin, warp_bin, value (avg error count)
        """
        edc_table = tables[0] if len(tables) > 0 else "gpu_edc_telemetry_v1"
        compute_table = tables[1] if len(tables) > 1 else "gpu_compute_efficiency_v1"

        query = f"""
        WITH edc_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(edc_table, 'time')}) AS time_bucket,
                SUM({get_columns(edc_table, 'error_count')}) AS error_count
            FROM {edc_table}
            WHERE {get_columns(edc_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(edc_table, 'time')} >= '{start_time}'
              AND {get_columns(edc_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket
        ),
        compute_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(compute_table, 'time')}) AS time_bucket,
                AVG(CASE WHEN {get_columns(compute_table, 'metric_id')} = 'GPU_UTILIZATION_PCT'
                    THEN {get_columns(compute_table, 'value_float')} END) AS GPU_UTILIZATION_PCT,
                AVG(CASE WHEN {get_columns(compute_table, 'metric_id')} = 'WARP_EXECUTION_EFFICIENCY_PCT'
                    THEN {get_columns(compute_table, 'value_float')} END) AS WARP_EXECUTION_EFFICIENCY_PCT
            FROM {compute_table}
            WHERE {get_columns(compute_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(compute_table, 'time')} >= '{start_time}'
              AND {get_columns(compute_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket
        )
        SELECT
            FLOOR(compute_agg.GPU_UTILIZATION_PCT / 10) * 10 AS util_bin,
            FLOOR(compute_agg.WARP_EXECUTION_EFFICIENCY_PCT / 10) * 10 AS warp_bin,
            AVG(COALESCE(edc_agg.error_count, 0)) AS value
        FROM compute_agg
        LEFT JOIN edc_agg
            ON compute_agg.time_bucket = edc_agg.time_bucket
        WHERE compute_agg.GPU_UTILIZATION_PCT IS NOT NULL
          AND compute_agg.WARP_EXECUTION_EFFICIENCY_PCT IS NOT NULL
        GROUP BY util_bin, warp_bin
        """
        
        return self._safe_query(query)

    def compute_gpu_edc_correlation(self,
                                   tables: list[str],
                                   start_time: str,
                                   end_time: str,
                                   selected: dict,
                                   time_bucket=TIME_BUCKET):
        """
        Correlation matrix data
        Returns: error_count, error_severity, GPU_UTILIZATION_PCT, WARP_EXECUTION_EFFICIENCY_PCT
        """
        edc_table = tables[0] if len(tables) > 0 else "gpu_edc_telemetry_v1"
        compute_table = tables[1] if len(tables) > 1 else "gpu_compute_efficiency_v1"

        query = f"""
        WITH edc_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(edc_table, 'time')}) AS time_bucket,
                SUM({get_columns(edc_table, 'error_count')}) AS error_count,
                MAX(CASE 
                    WHEN {get_columns(edc_table, 'error_severity')} = 'FATAL' THEN 4
                    WHEN {get_columns(edc_table, 'error_severity')} = 'UNCORRECTABLE' THEN 3
                    WHEN {get_columns(edc_table, 'error_severity')} = 'WARNING' THEN 2
                    ELSE 1
                END) AS error_severity
            FROM {edc_table}
            WHERE {get_columns(edc_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(edc_table, 'time')} >= '{start_time}'
              AND {get_columns(edc_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket
        ),
        compute_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(compute_table, 'time')}) AS time_bucket,
                AVG(CASE WHEN {get_columns(compute_table, 'metric_id')} = 'GPU_UTILIZATION_PCT'
                    THEN {get_columns(compute_table, 'value_float')} END) AS GPU_UTILIZATION_PCT,
                AVG(CASE WHEN {get_columns(compute_table, 'metric_id')} = 'WARP_EXECUTION_EFFICIENCY_PCT'
                    THEN {get_columns(compute_table, 'value_float')} END) AS WARP_EXECUTION_EFFICIENCY_PCT
            FROM {compute_table}
            WHERE {get_columns(compute_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(compute_table, 'time')} >= '{start_time}'
              AND {get_columns(compute_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket
        )
        SELECT
            COALESCE(edc_agg.error_count, 0) AS error_count,
            edc_agg.error_severity,
            compute_agg.GPU_UTILIZATION_PCT,
            compute_agg.WARP_EXECUTION_EFFICIENCY_PCT
        FROM compute_agg
        LEFT JOIN edc_agg
            ON compute_agg.time_bucket = edc_agg.time_bucket
        WHERE compute_agg.GPU_UTILIZATION_PCT IS NOT NULL
        """
        
        return self._safe_query(query)

    def compute_gpu_edc_timeline(self,
                                tables: list[str],
                                start_time: str,
                                end_time: str,
                                selected: dict,
                                time_bucket=TIME_BUCKET):
        """
        Event timeline with windowed aggregation
        Returns: time_window_start, error_count_sum, avg_gpu_util
        """
        edc_table = tables[0] if len(tables) > 0 else "gpu_edc_telemetry_v1"
        compute_table = tables[1] if len(tables) > 1 else "gpu_compute_efficiency_v1"

        query = f"""
        WITH edc_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(edc_table, 'time')}) AS time_bucket,
                SUM({get_columns(edc_table, 'error_count')}) AS error_count_sum
            FROM {edc_table}
            WHERE {get_columns(edc_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(edc_table, 'time')} >= '{start_time}'
              AND {get_columns(edc_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket
        ),
        compute_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(compute_table, 'time')}) AS time_bucket,
                AVG(CASE WHEN {get_columns(compute_table, 'metric_id')} = 'GPU_UTILIZATION_PCT'
                    THEN {get_columns(compute_table, 'value_float')} END) AS avg_gpu_util
            FROM {compute_table}
            WHERE {get_columns(compute_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(compute_table, 'time')} >= '{start_time}'
              AND {get_columns(compute_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket
        )
        SELECT
            compute_agg.time_bucket AS time_window_start,
            COALESCE(edc_agg.error_count_sum, 0) AS error_count_sum,
            compute_agg.avg_gpu_util
        FROM compute_agg
        LEFT JOIN edc_agg
            ON compute_agg.time_bucket = edc_agg.time_bucket
        ORDER BY time_window_start ASC
        """
        
        return self._safe_query(query)