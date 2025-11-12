import os
import sys
import pandas as pd
from datetime import datetime

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.append(BASE_DIR)
from telemetry_dashboard.backend.core.db_connector import InfluxDBConnector as InfluxReader
from telemetry_dashboard.backend.aggregations.research.mig_aggregations import MigAggregations
from telemetry_dashboard.backend.config import get_columns


# Global default time bucket (can be adjusted)
TIME_BUCKET = '1s'

class CacheEfficiencyQueries(MigAggregations):
    """
    Aggregations fetched directly from InfluxDB for cache telemetry and compute efficiency.
    load data from tabeles:
      - gpu_cache_telemetry_v1  (l1_hits, l1_misses, l2_hits, l2_misses, bytes, ...)
      - gpu_compute_efficiency_v1 (GPU_UTILIZATION_PCT, SM_OCCUPANCY_PCT, WARP_EXECUTION_EFFICIENCY_PCT, ...)
    """
    def __init__(self):
        super().__init__()
        self.reader = InfluxReader()

    def _safe_query(self, query):
        df = self.reader.query(query)
        if df is None:
            return pd.DataFrame()
        return df

    def get_available_gpus(self):
        query = """
        SELECT DISTINCT gpu_index
        FROM gpu_cache_telemetry_v1
        WHERE gpu_index IS NOT NULL
        ORDER BY gpu_index ASC
        """
        df = self._safe_query(query)
        if df.empty:
            # try fallback to compute table
            query2 = """
            SELECT DISTINCT gpu_index
            FROM gpu_compute_efficiency_v1
            WHERE gpu_index IS NOT NULL
            ORDER BY gpu_index ASC
            """
            df = self._safe_query(query2)
        if df.empty:
            return []
        return sorted(df['gpu_index'].dropna().astype(str).tolist())

    def compute_cache_timebucketed(self, tables: list[str], 
                                   start_time: str, 
                                   end_time: str, 
                                   selected: dict,
                                time_bucket=TIME_BUCKET):
        """
        Fetch GPU cache & compute efficiency metrics directly from InfluxDB.
        Table names are dynamic and columns adapt based on COLUMN_MAP.
        """
        cache_table = tables[0] if len(tables) > 0 else "gpu_cache_telemetry_v1"
        compute_table = tables[1] if len(tables) > 1 else "gpu_compute_efficiency_v1"


        query = f"""
        SELECT
            date_bin('{time_bucket}', cache_sub.{get_columns(cache_table, 'time')}) AS time_bucket,
            AVG(CAST(cache_sub.{get_columns(cache_table, 'l1_hits')} AS FLOAT)) AS l1_hits,
            AVG(CAST(cache_sub.{get_columns(cache_table, 'l1_misses')} AS FLOAT)) AS l1_misses,
            AVG(CAST(cache_sub.{get_columns(cache_table, 'l2_hits')} AS FLOAT)) AS l2_hits,
            AVG(CAST(cache_sub.{get_columns(cache_table, 'l2_misses')} AS FLOAT)) AS l2_misses,

            -- hit/miss rate
            AVG(CASE 
                WHEN (CAST(cache_sub.{get_columns(cache_table, 'l1_hits')} AS FLOAT) + CAST(cache_sub.{get_columns(cache_table, 'l1_misses')} AS FLOAT)) > 0 
                THEN CAST(cache_sub.{get_columns(cache_table, 'l1_hits')} AS FLOAT) / 
                    (CAST(cache_sub.{get_columns(cache_table, 'l1_hits')} AS FLOAT) + CAST(cache_sub.{get_columns(cache_table, 'l1_misses')} AS FLOAT))
                ELSE NULL 
            END) AS l1_hit_ratio,

            AVG(CASE 
                WHEN (CAST(cache_sub.{get_columns(cache_table, 'l2_hits')} AS FLOAT) + CAST(cache_sub.{get_columns(cache_table, 'l2_misses')} AS FLOAT)) > 0 
                THEN CAST(cache_sub.{get_columns(cache_table, 'l2_hits')} AS FLOAT) / 
                    (CAST(cache_sub.{get_columns(cache_table, 'l2_hits')} AS FLOAT) + CAST(cache_sub.{get_columns(cache_table, 'l2_misses')} AS FLOAT))
                ELSE NULL 
            END) AS l2_hit_ratio,

            AVG(CASE WHEN compute_sub.metric_id = 'GPU_UTILIZATION_PCT' THEN CAST(compute_sub.{get_columns(compute_table, 'value_float')} AS FLOAT) END) AS GPU_UTILIZATION_PCT,
            AVG(CASE WHEN compute_sub.metric_id = 'SM_OCCUPANCY_PCT' THEN CAST(compute_sub.{get_columns(compute_table, 'value_float')} AS FLOAT) END) AS SM_OCCUPANCY_PCT,
            AVG(CASE WHEN compute_sub.metric_id = 'WARP_EXECUTION_EFFICIENCY_PCT' THEN CAST(compute_sub.{get_columns(compute_table, 'value_float')} AS FLOAT) END) AS WARP_EXECUTION_EFFICIENCY_PCT

        FROM (
            SELECT {get_columns(cache_table, 'time')}, {get_columns(cache_table, 'l1_hits')}, {get_columns(cache_table, 'l1_misses')}, {get_columns(cache_table, 'l2_hits')}, {get_columns(cache_table, 'l2_misses')}, {get_columns(cache_table, 'gpu_index')}
            FROM {cache_table}
            WHERE {get_columns(cache_table, 'gpu_index')} = {int(selected['gpu_index'])}
            AND {get_columns(cache_table, 'time')} >= '{start_time}'
            AND {get_columns(cache_table, 'time')} <= '{end_time}'
        ) AS cache_sub
        LEFT JOIN (
            SELECT {get_columns(compute_table, 'time')}, {get_columns(compute_table, 'metric_id')}, {get_columns(compute_table, 'value_float')}, {get_columns(compute_table, 'gpu_index')}
            FROM {compute_table}
            WHERE {get_columns(compute_table, 'gpu_index')} = {int(selected['gpu_index'])}
            AND {get_columns(compute_table, 'time')} >= '{start_time}'
            AND {get_columns(compute_table, 'time')} <= '{end_time}'
        ) AS compute_sub
        ON cache_sub.{get_columns(cache_table, 'time')} = compute_sub.time AND cache_sub.{get_columns(cache_table, 'gpu_index')} = compute_sub.gpu_index
        GROUP BY time_bucket
        ORDER BY time_bucket ASC
        """

        df = self.reader.query(query)
        return df

    def compute_cache_scatter(self, tables: list[str], 
                                   start_time: str, 
                                   end_time: str, 
                                   selected: dict,
                                time_bucket=TIME_BUCKET):
        """
        Fetch scatter plot data directly from InfluxDB.
        Returns DataFrame with columns: time_bucket, l1_hit_ratio, WARP_EXECUTION_EFFICIENCY_PCT
        """
        cache_table = tables[0] if len(tables) > 0 else "gpu_cache_telemetry_v1"
        compute_table = tables[1] if len(tables) > 1 else "gpu_compute_efficiency_v1"

        query = f"""
        SELECT
            date_bin('{time_bucket}', cache_sub.{get_columns(cache_table, 'time')}) AS time_bucket,

            -- L1 hit ratio
            AVG(CASE 
                WHEN (CAST(cache_sub.{get_columns(cache_table, 'l1_hits')} AS FLOAT) + CAST(cache_sub.{get_columns(cache_table, 'l1_misses')} AS FLOAT)) > 0 
                THEN CAST(cache_sub.{get_columns(cache_table, 'l1_hits')} AS FLOAT) / 
                    (CAST(cache_sub.{get_columns(cache_table, 'l1_hits')} AS FLOAT) + CAST(cache_sub.{get_columns(cache_table, 'l1_misses')} AS FLOAT))
                ELSE NULL
            END) AS l1_hit_ratio,
            
            -- Warp Execution Efficiency
            AVG(CASE 
                WHEN compute_sub.metric_id = 'WARP_EXECUTION_EFFICIENCY_PCT' 
                THEN CAST(compute_sub.{get_columns(compute_table, 'value_float')} AS FLOAT)
            END) AS WARP_EXECUTION_EFFICIENCY_PCT

        FROM (
            SELECT {get_columns(cache_table, 'time')}, {get_columns(cache_table, 'l1_hits')}, {get_columns(cache_table, 'l1_misses')}, {get_columns(cache_table, 'gpu_index')}
            FROM {cache_table}
            WHERE {get_columns(cache_table, 'gpu_index')} = {int(selected['gpu_index'])}
            AND {get_columns(cache_table, 'time')} >= '{start_time}'
            AND {get_columns(cache_table, 'time')} <= '{end_time}'
        ) AS cache_sub
        LEFT JOIN (
            SELECT {get_columns(compute_table, 'time')}, {get_columns(compute_table, 'metric_id')}, {get_columns(compute_table, 'value_float')}, {get_columns(compute_table, 'gpu_index')}
            FROM {compute_table}
            WHERE {get_columns(compute_table, 'gpu_index')} = {int(selected['gpu_index'])}
            AND {get_columns(compute_table, 'metric_id')} = 'WARP_EXECUTION_EFFICIENCY_PCT'
            AND {get_columns(compute_table, 'time')} >= '{start_time}'
            AND {get_columns(compute_table, 'time')} <= '{end_time}'
        ) AS compute_sub
        ON cache_sub.{get_columns(cache_table, 'time')} = compute_sub.time AND cache_sub.{get_columns(cache_table, 'gpu_index')} = compute_sub.gpu_index

        GROUP BY time_bucket
        ORDER BY time_bucket ASC
        """

        df = self.reader.query(query)
        return df

    def compute_anomalies(self, tables: list[str], 
                                   start_time: str, 
                                   end_time: str, 
                                   selected: dict,
                                time_bucket=TIME_BUCKET):
        """
        Detect simple anomalies directly in InfluxDB:
        - L1 miss spikes > mean + 3*std
        - GPU utilization drop > 30% relative to mean
        Returns DataFrame with flags for different anomaly types.
        """
        cache_table = tables[0] if len(tables) > 0 else "gpu_cache_telemetry_v1"
        compute_table = tables[1] if len(tables) > 1 else "gpu_compute_efficiency_v1"

        query = f"""
        WITH base AS (
            SELECT
                date_bin('{time_bucket}', cache_sub.{get_columns(cache_table, 'time')}) AS time_bucket,
                AVG(CAST(cache_sub.{get_columns(cache_table, 'l1_hits')} AS FLOAT)) AS l1_hits,
                AVG(CAST(cache_sub.{get_columns(cache_table, 'l1_misses')} AS FLOAT)) AS l1_misses,
                AVG(CASE 
                    WHEN (CAST(cache_sub.{get_columns(cache_table, 'l1_hits')} AS FLOAT) + CAST(cache_sub.{get_columns(cache_table, 'l1_misses')} AS FLOAT)) > 0 
                    THEN CAST(cache_sub.{get_columns(cache_table, 'l1_misses')} AS FLOAT) / 
                        (CAST(cache_sub.{get_columns(cache_table, 'l1_hits')} AS FLOAT) + CAST(cache_sub.{get_columns(cache_table, 'l1_misses')} AS FLOAT))
                    ELSE NULL
                END) AS l1_miss_ratio,
                AVG(CASE WHEN compute_sub.metric_id = 'GPU_UTILIZATION_PCT'
                        THEN CAST(compute_sub.{get_columns(compute_table, 'value_float')} AS FLOAT)
                END) AS GPU_UTILIZATION_PCT
            FROM (
                SELECT {get_columns(cache_table, 'time')}, {get_columns(cache_table, 'l1_hits')}, {get_columns(cache_table, 'l1_misses')}, {get_columns(cache_table, 'gpu_index')}
                FROM {cache_table}
                WHERE {get_columns(cache_table, 'gpu_index')} = {int(selected['gpu_index'])}
                AND {get_columns(cache_table, 'time')} >= '{start_time}'
                AND {get_columns(cache_table, 'time')} <= '{end_time}'
            ) AS cache_sub
            LEFT JOIN (
                SELECT {get_columns(compute_table, 'time')}, {get_columns(compute_table, 'metric_id')}, {get_columns(compute_table, 'value_float')}, {get_columns(compute_table, 'gpu_index')}
                FROM {compute_table}
                WHERE {get_columns(compute_table, 'gpu_index')} = {int(selected['gpu_index'])}
                AND {get_columns(compute_table, 'metric_id')} = 'GPU_UTILIZATION_PCT'
                AND {get_columns(compute_table, 'time')} >= '{start_time}'
                AND {get_columns(compute_table, 'time')} <= '{end_time}'
            ) AS compute_sub
            ON cache_sub.{get_columns(cache_table, 'time')} = compute_sub.time AND cache_sub.{get_columns(cache_table, 'gpu_index')} = compute_sub.gpu_index
            GROUP BY time_bucket
            ORDER BY time_bucket ASC
        )
        SELECT *,
            CASE 
                WHEN l1_miss_ratio > (AVG(l1_miss_ratio) OVER () + 3 * STDDEV_POP(l1_miss_ratio) OVER ())
                THEN TRUE ELSE FALSE
            END AS anomaly_l1_miss_spike,

            CASE
                WHEN GPU_UTILIZATION_PCT < 0.7 * AVG(GPU_UTILIZATION_PCT) OVER ()
                THEN TRUE ELSE FALSE
            END AS anomaly_util_drop,

            CASE
                WHEN (l1_miss_ratio > (AVG(l1_miss_ratio) OVER () + 3 * STDDEV_POP(l1_miss_ratio) OVER ()))
                OR (GPU_UTILIZATION_PCT < 0.7 * AVG(GPU_UTILIZATION_PCT) OVER ())
                THEN TRUE ELSE FALSE
            END AS anomaly
        FROM base
        ORDER BY time_bucket ASC
        """

        df = self.reader.query(query)
        return df
