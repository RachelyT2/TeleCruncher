import os
import sys
import pandas as pd
import numpy as np
from datetime import datetime
from src.io.influx_reader import InfluxReader
from src.aggregations.research.mig_aggregations import MigAggregations
from src.utils.decorators import measure_performance_streaming, auto_streaming_wrapper

# Dash / Plotly
from dash import Dash, dcc, html, Input, Output
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from dash.exceptions import PreventUpdate

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)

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

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_cache_timebucketed(self, gpu_index, time_bucket=TIME_BUCKET):
        """
        Fetch GPU cache & compute efficiency metrics directly from InfluxDB.
        No fallback to local computation.
        """
        # query = f"""
        # SELECT
        #     date_bin('{time_bucket}', cache_sub.time) AS time_bucket,
        #     AVG(CAST(cache_sub.l1_hits AS FLOAT)) AS l1_hits,
        #     AVG(CAST(cache_sub.l1_misses AS FLOAT)) AS l1_misses,
        #     AVG(CAST(cache_sub.l2_hits AS FLOAT)) AS l2_hits,
        #     AVG(CAST(cache_sub.l2_misses AS FLOAT)) AS l2_misses,
        #     -- hit/miss rate
        #     AVG(CASE 
        #         WHEN (cache_sub.l1_hits + cache_sub.l1_misses) > 0 
        #         THEN cache_sub.l1_hits / (cache_sub.l1_hits + cache_sub.l1_misses)
        #         ELSE NULL END) AS l1_hit_ratio,
        #     AVG(CASE 
        #         WHEN (cache_sub.l2_hits + cache_sub.l2_misses) > 0 
        #         THEN cache_sub.l2_hits / (cache_sub.l2_hits + cache_sub.l2_misses)
        #         ELSE NULL END) AS l2_hit_ratio,

        #     AVG(CASE WHEN compute_sub.metric_id = 'GPU_UTILIZATION_PCT' THEN CAST(compute_sub.value_float AS FLOAT) END) AS GPU_UTILIZATION_PCT,
        #     AVG(CASE WHEN compute_sub.metric_id = 'SM_OCCUPANCY_PCT' THEN CAST(compute_sub.value_float AS FLOAT) END) AS SM_OCCUPANCY_PCT,
        #     AVG(CASE WHEN compute_sub.metric_id = 'WARP_EXECUTION_EFFICIENCY_PCT' THEN CAST(compute_sub.value_float AS FLOAT) END) AS WARP_EXECUTION_EFFICIENCY_PCT
        # FROM (
        #     SELECT time, l1_hits, l1_misses, l2_hits, l2_misses, gpu_index 
        #     FROM gpu_cache_telemetry_v1 
        #     WHERE gpu_index = {int(gpu_index)}
        # ) AS cache_sub
        # LEFT JOIN (
        #     SELECT time, metric_id, value_float, gpu_index 
        #     FROM gpu_compute_efficiency_v1 
        #     WHERE gpu_index = {int(gpu_index)}
        # ) AS compute_sub
        # ON cache_sub.time = compute_sub.time AND cache_sub.gpu_index = compute_sub.gpu_index
        # GROUP BY time_bucket
        # ORDER BY time_bucket ASC
        # """

        query = f"""
        SELECT
            date_bin('{time_bucket}', cache_sub.time) AS time_bucket,
            AVG(CAST(cache_sub.l1_hits AS FLOAT)) AS l1_hits,
            AVG(CAST(cache_sub.l1_misses AS FLOAT)) AS l1_misses,
            AVG(CAST(cache_sub.l2_hits AS FLOAT)) AS l2_hits,
            AVG(CAST(cache_sub.l2_misses AS FLOAT)) AS l2_misses,

            -- hit/miss rate with conversion to FLOAT
            AVG(CASE 
                WHEN (CAST(cache_sub.l1_hits AS FLOAT) + CAST(cache_sub.l1_misses AS FLOAT)) > 0 
                THEN CAST(cache_sub.l1_hits AS FLOAT) / 
                    (CAST(cache_sub.l1_hits AS FLOAT) + CAST(cache_sub.l1_misses AS FLOAT))
                ELSE NULL 
            END) AS l1_hit_ratio,

            AVG(CASE 
                WHEN (CAST(cache_sub.l2_hits AS FLOAT) + CAST(cache_sub.l2_misses AS FLOAT)) > 0 
                THEN CAST(cache_sub.l2_hits AS FLOAT) / 
                    (CAST(cache_sub.l2_hits AS FLOAT) + CAST(cache_sub.l2_misses AS FLOAT))
                ELSE NULL 
            END) AS l2_hit_ratio,

            AVG(CASE WHEN compute_sub.metric_id = 'GPU_UTILIZATION_PCT' THEN CAST(compute_sub.value_float AS FLOAT) END) AS GPU_UTILIZATION_PCT,
            AVG(CASE WHEN compute_sub.metric_id = 'SM_OCCUPANCY_PCT' THEN CAST(compute_sub.value_float AS FLOAT) END) AS SM_OCCUPANCY_PCT,
            AVG(CASE WHEN compute_sub.metric_id = 'WARP_EXECUTION_EFFICIENCY_PCT' THEN CAST(compute_sub.value_float AS FLOAT) END) AS WARP_EXECUTION_EFFICIENCY_PCT

        FROM (
            SELECT time, l1_hits, l1_misses, l2_hits, l2_misses, gpu_index 
            FROM gpu_cache_telemetry_v1 
            WHERE gpu_index = {int(gpu_index)}
        ) AS cache_sub
        LEFT JOIN (
            SELECT time, metric_id, value_float, gpu_index 
            FROM gpu_compute_efficiency_v1 
            WHERE gpu_index = {int(gpu_index)}
        ) AS compute_sub
        ON cache_sub.time = compute_sub.time AND cache_sub.gpu_index = compute_sub.gpu_index
        GROUP BY time_bucket
        ORDER BY time_bucket ASC
        """

        df = self.reader.query(query)
        return df

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_cache_scatter(self, gpu_index, time_bucket=TIME_BUCKET):
        """
        Fetch scatter plot data directly from InfluxDB.
        Returns DataFrame with columns: time_bucket, l1_hit_ratio, WARP_EXECUTION_EFFICIENCY_PCT
        """
        query = f"""
        SELECT
            date_bin('{time_bucket}', cache_sub.time) AS time_bucket,
            
            -- L1 hit ratio
            AVG(CASE 
                WHEN (CAST(cache_sub.l1_hits AS FLOAT) + CAST(cache_sub.l1_misses AS FLOAT)) > 0 
                THEN CAST(cache_sub.l1_hits AS FLOAT) / 
                    (CAST(cache_sub.l1_hits AS FLOAT) + CAST(cache_sub.l1_misses AS FLOAT))
                ELSE NULL
            END) AS l1_hit_ratio,
            
            -- Warp Execution Efficiency
            AVG(CASE 
                WHEN compute_sub.metric_id = 'WARP_EXECUTION_EFFICIENCY_PCT' 
                THEN CAST(compute_sub.value_float AS FLOAT)
            END) AS WARP_EXECUTION_EFFICIENCY_PCT

        FROM (
            SELECT time, l1_hits, l1_misses, gpu_index
            FROM gpu_cache_telemetry_v1
            WHERE gpu_index = {int(gpu_index)}
        ) AS cache_sub
        LEFT JOIN (
            SELECT time, metric_id, value_float, gpu_index
            FROM gpu_compute_efficiency_v1
            WHERE gpu_index = {int(gpu_index)}
            AND metric_id = 'WARP_EXECUTION_EFFICIENCY_PCT'
        ) AS compute_sub
        ON cache_sub.time = compute_sub.time AND cache_sub.gpu_index = compute_sub.gpu_index

        GROUP BY time_bucket
        ORDER BY time_bucket ASC
        """

        df = self.reader.query(query)
        return df

    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_anomalies(self, gpu_index, time_bucket=TIME_BUCKET):
        """
        Detect simple anomalies directly in InfluxDB:
        - L1 miss spikes > mean + 3*std
        - GPU utilization drop > 30% relative to mean
        Returns DataFrame with flags for different anomaly types.
        """
        query = f"""
        WITH base AS (
            SELECT
                date_bin('{time_bucket}', cache_sub.time) AS time_bucket,
                AVG(CAST(cache_sub.l1_hits AS FLOAT)) AS l1_hits,
                AVG(CAST(cache_sub.l1_misses AS FLOAT)) AS l1_misses,
                AVG(CASE 
                    WHEN (CAST(cache_sub.l1_hits AS FLOAT) + CAST(cache_sub.l1_misses AS FLOAT)) > 0 
                    THEN CAST(cache_sub.l1_misses AS FLOAT) / 
                        (CAST(cache_sub.l1_hits AS FLOAT) + CAST(cache_sub.l1_misses AS FLOAT))
                    ELSE NULL
                END) AS l1_miss_ratio,
                AVG(CASE WHEN compute_sub.metric_id = 'GPU_UTILIZATION_PCT'
                        THEN CAST(compute_sub.value_float AS FLOAT)
                END) AS GPU_UTILIZATION_PCT
            FROM (
                SELECT time, l1_hits, l1_misses, gpu_index
                FROM gpu_cache_telemetry_v1
                WHERE gpu_index = {int(gpu_index)}
            ) AS cache_sub
            LEFT JOIN (
                SELECT time, metric_id, value_float, gpu_index
                FROM gpu_compute_efficiency_v1
                WHERE gpu_index = {int(gpu_index)}
                AND metric_id = 'GPU_UTILIZATION_PCT'
            ) AS compute_sub
            ON cache_sub.time = compute_sub.time AND cache_sub.gpu_index = compute_sub.gpu_index
            GROUP BY time_bucket
            ORDER BY time_bucket ASC
        )
        SELECT *,
            -- אנומליה L1 miss spike
            CASE 
                WHEN l1_miss_ratio > (AVG(l1_miss_ratio) OVER () + 3 * STDDEV_POP(l1_miss_ratio) OVER ())
                THEN TRUE ELSE FALSE
            END AS anomaly_l1_miss_spike,

            -- אנומליה GPU utilization drop
            CASE
                WHEN GPU_UTILIZATION_PCT < 0.7 * AVG(GPU_UTILIZATION_PCT) OVER ()
                THEN TRUE ELSE FALSE
            END AS anomaly_util_drop,

            -- אנומליה כללית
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