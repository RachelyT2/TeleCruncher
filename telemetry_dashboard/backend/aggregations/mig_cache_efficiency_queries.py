import os
import sys
import pandas as pd
from datetime import datetime

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.append(BASE_DIR)

from telemetry_dashboard.backend.core.db_connector import InfluxDBConnector as InfluxReader
from telemetry_dashboard.backend.aggregations.research.mig_aggregations import MigAggregations
from telemetry_dashboard.backend.config import get_columns


TIME_BUCKET = '1s'


class MigCacheEfficiencyQueries(MigAggregations):
    """
    Analyze relationship between MIG profiles and GPU cache efficiency.
    Combines:
      - gpu_mig_telemetry_v1 (gpu_i_profile, gpu_i_id, metric_id, value_bits)
      - gpu_cache_telemetry_v1 (l1_hits, l1_misses, l2_hits, l2_misses, gpu_index)
    """

    def __init__(self):
        super().__init__()
        self.reader = InfluxReader()

    def _safe_query(self, query: str) -> pd.DataFrame:
        df = self.reader.query(query)
        if df is None:
            return pd.DataFrame()
        return df

    def get_available_profiles(self):
        """Return distinct MIG profiles available."""
        query = """
        SELECT DISTINCT gpu_i_profile
        FROM gpu_mig_telemetry_v1
        WHERE gpu_i_profile IS NOT NULL
        ORDER BY gpu_i_profile ASC
        """


        df = self._safe_query(query)
        return sorted(df['gpu_i_profile'].dropna().astype(str).tolist()) if not df.empty else []
    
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
            FROM gpu_mig_telemetry_v1
            WHERE gpu_index IS NOT NULL
            ORDER BY gpu_index ASC
            """
            df = self._safe_query(query2)
        if df.empty:
            return []
        return sorted(df['gpu_index'].dropna().astype(str).tolist())


    def compute_mig_cache_efficiency(self,
                                     tables: list[str],
                                     start_time: str,
                                     end_time: str,
                                     selected: dict,
                                     time_bucket=TIME_BUCKET):
        """
        Correlate MIG profiles with cache hit ratios.

        Returns:
          DataFrame with columns:
          - time_bucket
          - gpu_i_profile
          - l1_hit_ratio
          - l2_hit_ratio
          - MIG_UTILIZATION_PCT
          - MIG_MEMORY_UTIL_PCT
        """

        mig_table = tables[0] if len(tables) > 0 else "gpu_mig_telemetry_v1"
        cache_table = tables[1] if len(tables) > 1 else "gpu_cache_telemetry_v1"

        query = f"""
        WITH cache_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(cache_table, 'time')}) AS time_bucket,
                {get_columns(cache_table, 'gpu_index')},
                AVG(CAST({get_columns(cache_table, 'l1_hits')} AS FLOAT)) AS l1_hits,
                AVG(CAST({get_columns(cache_table, 'l1_misses')} AS FLOAT)) AS l1_misses,
                AVG(CAST({get_columns(cache_table, 'l2_hits')} AS FLOAT)) AS l2_hits,
                AVG(CAST({get_columns(cache_table, 'l2_misses')} AS FLOAT)) AS l2_misses
            FROM {cache_table}
            WHERE {get_columns(cache_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(cache_table, 'time')} >= '{start_time}'
              AND {get_columns(cache_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket, {get_columns(cache_table, 'gpu_index')}
        ),
        mig_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(mig_table, 'time')}) AS time_bucket,
                {get_columns(mig_table, 'gpu_i_profile')},
                AVG(CASE WHEN {get_columns(mig_table, 'metric_id')} = 'UTILIZATION_PCT'
                    THEN CAST({get_columns(mig_table, 'value_bits')} AS FLOAT) END) AS MIG_UTILIZATION_PCT
            FROM {mig_table}
            WHERE {get_columns(mig_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(mig_table, 'time')} >= '{start_time}'
              AND {get_columns(mig_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket, {get_columns(mig_table, 'gpu_i_profile')}
        ),
        efficiency_calc AS (
            SELECT
                mig_agg.gpu_i_profile,
                mig_agg.time_bucket,
                -- Overall hit ratio
                ((cache_agg.l1_hits + cache_agg.l2_hits) / 
                 NULLIF(cache_agg.l1_hits + cache_agg.l1_misses + cache_agg.l2_hits + cache_agg.l2_misses, 0)) AS hit_ratio,
                mig_agg.MIG_UTILIZATION_PCT / 100.0 AS utilization_ratio,
                -- Efficiency Index
                (((cache_agg.l1_hits + cache_agg.l2_hits) / 
                  NULLIF(cache_agg.l1_hits + cache_agg.l1_misses + cache_agg.l2_hits + cache_agg.l2_misses, 0)) 
                 * (mig_agg.MIG_UTILIZATION_PCT / 100.0)) AS efficiency_index
            FROM mig_agg
            INNER JOIN cache_agg
                ON mig_agg.time_bucket = cache_agg.time_bucket
            WHERE (cache_agg.l1_hits + cache_agg.l1_misses) > 0
              AND mig_agg.MIG_UTILIZATION_PCT IS NOT NULL
        )
        SELECT
            gpu_i_profile,
            AVG(efficiency_index) AS avg_efficiency_index,
            AVG(hit_ratio) AS avg_hit_ratio,
            AVG(utilization_ratio) AS avg_utilization,
            MIN(efficiency_index) AS min_efficiency,
            MAX(efficiency_index) AS max_efficiency,
            STDDEV_POP(efficiency_index) AS stddev_efficiency,
            COUNT(*) AS sample_count
        FROM efficiency_calc
        GROUP BY gpu_i_profile
        ORDER BY avg_efficiency_index DESC
        """
        
        df = self._safe_query(query)
        return df

    def compute_hit_ratio_vs_utilization(self,
                                        tables: list[str],
                                        start_time: str,
                                        end_time: str,
                                        selected: dict,
                                        time_bucket=TIME_BUCKET):
        """
        ✅ Optimized InfluxDB3-compatible version.
        Uses date_bin_gapfill only on MIG table,
        and joins cache data by small time window (no LATERAL).
        """

        mig_table = tables[0] if len(tables) > 0 else "gpu_mig_telemetry_v1"
        cache_table = tables[1] if len(tables) > 1 else "gpu_cache_telemetry_v1"

        # ± טולרנס של זמן בין הדגימות
        join_tolerance = "500 milliseconds"

        query = f"""
        WITH mig_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(mig_table, 'time')}) AS time_bucket,
                {get_columns(mig_table, 'gpu_i_profile')},
                AVG(CASE WHEN {get_columns(mig_table, 'metric_id')} = 'GPU_UTILIZATION'
                    THEN CAST({get_columns(mig_table, 'value_bits')} AS FLOAT) END) AS MIG_UTILIZATION_PCT,
                AVG(CASE WHEN {get_columns(mig_table, 'metric_id')} = 'MEMORY_UTILIZATION'
                    THEN CAST({get_columns(mig_table, 'value_bits')} AS FLOAT) END) AS MIG_MEMORY_UTIL_PCT
            FROM {mig_table}
            WHERE {get_columns(mig_table, 'gpu_index')} = {selected['gpu_index']}
            AND {get_columns(mig_table, 'time')} >= '{start_time}'
            AND {get_columns(mig_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket, {get_columns(mig_table, 'gpu_i_profile')}
        ),
        cache_agg AS (
            SELECT
                {get_columns(cache_table, 'time')} AS cache_time,
                {get_columns(cache_table, 'gpu_index')},
                AVG(CAST({get_columns(cache_table, 'l1_hits')} AS FLOAT)) AS l1_hits,
                AVG(CAST({get_columns(cache_table, 'l1_misses')} AS FLOAT)) AS l1_misses,
                AVG(CAST({get_columns(cache_table, 'l2_hits')} AS FLOAT)) AS l2_hits,
                AVG(CAST({get_columns(cache_table, 'l2_misses')} AS FLOAT)) AS l2_misses
            FROM {cache_table}
            WHERE {get_columns(cache_table, 'gpu_index')} = {selected['gpu_index']}
            AND {get_columns(cache_table, 'time')} >= '{start_time}'
            AND {get_columns(cache_table, 'time')} <= '{end_time}'
            GROUP BY cache_time, {get_columns(cache_table, 'gpu_index')}
        )
        SELECT
            mig_agg.time_bucket,
            mig_agg.gpu_i_profile,
            mig_agg.MIG_UTILIZATION_PCT,
            mig_agg.MIG_MEMORY_UTIL_PCT,
            (cache_agg.l1_hits / NULLIF(cache_agg.l1_hits + cache_agg.l1_misses, 0)) AS l1_hit_ratio,
            (cache_agg.l2_hits / NULLIF(cache_agg.l2_hits + cache_agg.l2_misses, 0)) AS l2_hit_ratio
        FROM mig_agg
        LEFT JOIN cache_agg
        ON cache_agg.cache_time BETWEEN
            mig_agg.time_bucket - INTERVAL '{join_tolerance}'
            AND mig_agg.time_bucket + INTERVAL '{join_tolerance}'
        WHERE mig_agg.MIG_UTILIZATION_PCT IS NOT NULL
        ORDER BY mig_agg.gpu_i_profile, mig_agg.MIG_UTILIZATION_PCT ASC
        """

        df = self._safe_query(query)
        return df

    def compute_profile_comparison_stats(self,
                                        tables: list[str],
                                        start_time: str,
                                        end_time: str,
                                        selected: dict,
                                         time_bucket=TIME_BUCKET):
        """
        📊 2. Statistical comparison of MIG profiles for boxplot/violin visualization.
        
        Returns aggregated statistics per profile to identify if smaller profiles
        have consistently lower cache hit ratios.
        
        Returns:
          DataFrame with columns:
          - gpu_i_profile
          - l1_hit_ratio (individual samples for boxplot)
          - l2_hit_ratio
          - time_bucket
        """

        mig_table = tables[0] if len(tables) > 0 else "gpu_mig_telemetry_v1"
        cache_table = tables[1] if len(tables) > 1 else "gpu_cache_telemetry_v1"

        query = f"""
        WITH cache_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(cache_table, 'time')}) AS time_bucket,
                {get_columns(cache_table, 'gpu_index')},
                AVG(CAST({get_columns(cache_table, 'l1_hits')} AS FLOAT)) AS l1_hits,
                AVG(CAST({get_columns(cache_table, 'l1_misses')} AS FLOAT)) AS l1_misses,
                AVG(CAST({get_columns(cache_table, 'l2_hits')} AS FLOAT)) AS l2_hits,
                AVG(CAST({get_columns(cache_table, 'l2_misses')} AS FLOAT)) AS l2_misses
            FROM {cache_table}
            WHERE {get_columns(cache_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(cache_table, 'time')} >= '{start_time}'
              AND {get_columns(cache_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket, {get_columns(cache_table, 'gpu_index')}
        ),
        mig_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(mig_table, 'time')}) AS time_bucket,
                {get_columns(mig_table, 'gpu_i_profile')}
            FROM {mig_table}
            WHERE {get_columns(mig_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(mig_table, 'time')} >= '{start_time}'
              AND {get_columns(mig_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket, {get_columns(mig_table, 'gpu_i_profile')}
        )
        SELECT
            mig_agg.gpu_i_profile,
            mig_agg.time_bucket,
            (cache_agg.l1_hits / NULLIF(cache_agg.l1_hits + cache_agg.l1_misses, 0)) AS l1_hit_ratio,
            (cache_agg.l2_hits / NULLIF(cache_agg.l2_hits + cache_agg.l2_misses, 0)) AS l2_hit_ratio,
            cache_agg.l1_hits,
            cache_agg.l1_misses,
            cache_agg.l2_hits,
            cache_agg.l2_misses
        FROM mig_agg
        INNER JOIN cache_agg
            ON mig_agg.time_bucket = cache_agg.time_bucket
        WHERE (cache_agg.l1_hits + cache_agg.l1_misses) > 0
        ORDER BY mig_agg.gpu_i_profile, mig_agg.time_bucket ASC
        """
        
        df = self._safe_query(query)
        return df

    def compute_l1_vs_l2_dependency(self,
                                     tables: list[str],
                                     start_time: str,
                                     end_time: str,
                                     selected: dict,
                                    time_bucket=TIME_BUCKET):
        """
        🔄 3. Analyze L1 vs L2 cache dependency patterns.
        
        Shows if smaller profiles rely more heavily on L2 cache (L1 low, L2 high),
        indicating upper-level bottlenecks.
        
        Returns:
          DataFrame with columns:
          - gpu_i_profile
          - l1_hit_ratio
          - l2_hit_ratio
          - time_bucket
          - l1_miss_count (for size indication)
        """

        mig_table = tables[0] if len(tables) > 0 else "gpu_mig_telemetry_v1"
        cache_table = tables[1] if len(tables) > 1 else "gpu_cache_telemetry_v1"

        query = f"""
        WITH cache_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(cache_table, 'time')}) AS time_bucket,
                {get_columns(cache_table, 'gpu_index')},
                AVG(CAST({get_columns(cache_table, 'l1_hits')} AS FLOAT)) AS l1_hits,
                AVG(CAST({get_columns(cache_table, 'l1_misses')} AS FLOAT)) AS l1_misses,
                AVG(CAST({get_columns(cache_table, 'l2_hits')} AS FLOAT)) AS l2_hits,
                AVG(CAST({get_columns(cache_table, 'l2_misses')} AS FLOAT)) AS l2_misses
            FROM {cache_table}
            WHERE {get_columns(cache_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(cache_table, 'time')} >= '{start_time}'
              AND {get_columns(cache_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket, {get_columns(cache_table, 'gpu_index')}
        ),
        mig_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(mig_table, 'time')}) AS time_bucket,
                {get_columns(mig_table, 'gpu_i_profile')}
            FROM {mig_table}
            WHERE {get_columns(mig_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(mig_table, 'time')} >= '{start_time}'
              AND {get_columns(mig_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket, {get_columns(mig_table, 'gpu_i_profile')}
        )
        SELECT
            mig_agg.gpu_i_profile,
            mig_agg.time_bucket,
            (cache_agg.l1_hits / NULLIF(cache_agg.l1_hits + cache_agg.l1_misses, 0)) AS l1_hit_ratio,
            (cache_agg.l2_hits / NULLIF(cache_agg.l2_hits + cache_agg.l2_misses, 0)) AS l2_hit_ratio,
            cache_agg.l1_misses AS l1_miss_count,
            cache_agg.l2_misses AS l2_miss_count,
            -- Calculate L2 dependency ratio
            CASE 
                WHEN (cache_agg.l1_hits + cache_agg.l1_misses) > 0 
                THEN cache_agg.l2_hits / NULLIF(cache_agg.l1_misses, 0)
                ELSE NULL
            END AS l2_dependency_ratio
        FROM mig_agg
        INNER JOIN cache_agg
            ON mig_agg.time_bucket = cache_agg.time_bucket
        WHERE (cache_agg.l1_hits + cache_agg.l1_misses) > 0
          AND (cache_agg.l2_hits + cache_agg.l2_misses) > 0
        ORDER BY mig_agg.gpu_i_profile, mig_agg.time_bucket ASC
        """
        
        df = self._safe_query(query)
        return df

    def compute_correlation_matrix_data(self,
                                     tables: list[str],
                                     start_time: str,
                                     end_time: str,
                                     selected: dict,
                                        time_bucket=TIME_BUCKET):
        """
        🔥 4. Compute metrics for correlation heatmap analysis.
        
        Returns all relevant metrics to calculate Pearson/Spearman correlations
        between utilization, hit ratios, and other performance indicators.
        
        Returns:
          DataFrame with columns:
          - time_bucket
          - gpu_i_profile
          - l1_hit_ratio
          - l2_hit_ratio
          - MIG_UTILIZATION_PCT
          - MIG_MEMORY_UTIL_PCT
          - total_cache_misses
          - total_cache_accesses
        """

        mig_table = tables[0] if len(tables) > 0 else "gpu_mig_telemetry_v1"
        cache_table = tables[1] if len(tables) > 1 else "gpu_cache_telemetry_v1"

        query = f"""
        WITH cache_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(cache_table, 'time')}) AS time_bucket,
                {get_columns(cache_table, 'gpu_index')},
                AVG(CAST({get_columns(cache_table, 'l1_hits')} AS FLOAT)) AS l1_hits,
                AVG(CAST({get_columns(cache_table, 'l1_misses')} AS FLOAT)) AS l1_misses,
                AVG(CAST({get_columns(cache_table, 'l2_hits')} AS FLOAT)) AS l2_hits,
                AVG(CAST({get_columns(cache_table, 'l2_misses')} AS FLOAT)) AS l2_misses
            FROM {cache_table}
            WHERE {get_columns(cache_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(cache_table, 'time')} >= '{start_time}'
              AND {get_columns(cache_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket, {get_columns(cache_table, 'gpu_index')}
        ),
        mig_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(mig_table, 'time')}) AS time_bucket,
                {get_columns(mig_table, 'gpu_i_profile')},
                AVG(CASE WHEN {get_columns(mig_table, 'metric_id')} = 'UTILIZATION_PCT'
                    THEN CAST({get_columns(mig_table, 'value_bits')} AS FLOAT) END) AS MIG_UTILIZATION_PCT,
                AVG(CASE WHEN {get_columns(mig_table, 'metric_id')} = 'MEMORY_UTILIZATION_PCT'
                    THEN CAST({get_columns(mig_table, 'value_bits')} AS FLOAT) END) AS MIG_MEMORY_UTIL_PCT,
                AVG(CASE WHEN {get_columns(mig_table, 'metric_id')} = 'POWER_USAGE_W'
                    THEN CAST({get_columns(mig_table, 'value_bits')} AS FLOAT) END) AS POWER_USAGE_W,
                AVG(CASE WHEN {get_columns(mig_table, 'metric_id')} = 'TEMPERATURE_C'
                    THEN CAST({get_columns(mig_table, 'value_bits')} AS FLOAT) END) AS TEMPERATURE_C
            FROM {mig_table}
            WHERE {get_columns(mig_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(mig_table, 'time')} >= '{start_time}'
              AND {get_columns(mig_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket, {get_columns(mig_table, 'gpu_i_profile')}
        )
        SELECT
            mig_agg.time_bucket,
            mig_agg.gpu_i_profile,
            mig_agg.MIG_UTILIZATION_PCT,
            mig_agg.MIG_MEMORY_UTIL_PCT,
            mig_agg.POWER_USAGE_W,
            mig_agg.TEMPERATURE_C,
            (cache_agg.l1_hits / NULLIF(cache_agg.l1_hits + cache_agg.l1_misses, 0)) AS l1_hit_ratio,
            (cache_agg.l2_hits / NULLIF(cache_agg.l2_hits + cache_agg.l2_misses, 0)) AS l2_hit_ratio,
            (cache_agg.l1_misses + cache_agg.l2_misses) AS total_cache_misses,
            (cache_agg.l1_hits + cache_agg.l1_misses + cache_agg.l2_hits + cache_agg.l2_misses) AS total_cache_accesses,
            ((cache_agg.l1_hits + cache_agg.l2_hits) / 
             NULLIF(cache_agg.l1_hits + cache_agg.l1_misses + cache_agg.l2_hits + cache_agg.l2_misses, 0)) AS overall_hit_ratio
        FROM mig_agg
        INNER JOIN cache_agg
            ON mig_agg.time_bucket = cache_agg.time_bucket
        WHERE (cache_agg.l1_hits + cache_agg.l1_misses) > 0
        ORDER BY mig_agg.gpu_i_profile, mig_agg.time_bucket ASC
        """
        
        df = self._safe_query(query)
        return df

    def compute_temporal_stability(self,
                                     tables: list[str],
                                     start_time: str,
                                     end_time: str,
                                     selected: dict,
                                     time_bucket=TIME_BUCKET,
                                    rolling_window: int = 10):
        """
        ⏱️ 5. Compute rolling statistics for temporal stability analysis.
        
        Returns data with rolling mean and standard deviation to identify
        if smaller profiles show higher variance in cache performance.
        
        Note: Rolling calculations done in SQL for efficiency.
        
        Returns:
          DataFrame with columns:
          - time_bucket
          - gpu_i_profile
          - l1_hit_ratio
          - l2_hit_ratio
          - rolling_l1_mean (moving average)
          - rolling_l1_stddev
          - rolling_l2_mean
          - rolling_l2_stddev
        """

        mig_table = tables[0] if len(tables) > 0 else "gpu_mig_telemetry_v1"
        cache_table = tables[1] if len(tables) > 1 else "gpu_cache_telemetry_v1"

        query = f"""
        WITH cache_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(cache_table, 'time')}) AS time_bucket,
                {get_columns(cache_table, 'gpu_index')},
                AVG(CAST({get_columns(cache_table, 'l1_hits')} AS FLOAT)) AS l1_hits,
                AVG(CAST({get_columns(cache_table, 'l1_misses')} AS FLOAT)) AS l1_misses,
                AVG(CAST({get_columns(cache_table, 'l2_hits')} AS FLOAT)) AS l2_hits,
                AVG(CAST({get_columns(cache_table, 'l2_misses')} AS FLOAT)) AS l2_misses
            FROM {cache_table}
            WHERE {get_columns(cache_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(cache_table, 'time')} >= '{start_time}'
              AND {get_columns(cache_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket, {get_columns(cache_table, 'gpu_index')}
        ),
        mig_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(mig_table, 'time')}) AS time_bucket,
                {get_columns(mig_table, 'gpu_i_profile')}
            FROM {mig_table}
            WHERE {get_columns(mig_table, 'gpu_index')} = {selected['gpu_index']}
              AND {get_columns(mig_table, 'time')} >= '{start_time}'
              AND {get_columns(mig_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket, {get_columns(mig_table, 'gpu_i_profile')}
        ),
        combined AS (
            SELECT
                mig_agg.gpu_i_profile,
                mig_agg.time_bucket,
                (cache_agg.l1_hits / NULLIF(cache_agg.l1_hits + cache_agg.l1_misses, 0)) AS l1_hit_ratio,
                (cache_agg.l2_hits / NULLIF(cache_agg.l2_hits + cache_agg.l2_misses, 0)) AS l2_hit_ratio
            FROM mig_agg
            INNER JOIN cache_agg
                ON mig_agg.time_bucket = cache_agg.time_bucket
            WHERE (cache_agg.l1_hits + cache_agg.l1_misses) > 0
        )
        SELECT
            gpu_i_profile,
            time_bucket,
            l1_hit_ratio,
            l2_hit_ratio,
            -- Rolling statistics using window functions
            AVG(l1_hit_ratio) OVER (
                PARTITION BY gpu_i_profile 
                ORDER BY time_bucket 
                ROWS BETWEEN {rolling_window - 1} PRECEDING AND CURRENT ROW
            ) AS rolling_l1_mean,
            STDDEV_POP(l1_hit_ratio) OVER (
                PARTITION BY gpu_i_profile 
                ORDER BY time_bucket 
                ROWS BETWEEN {rolling_window - 1} PRECEDING AND CURRENT ROW
            ) AS rolling_l1_stddev,
            AVG(l2_hit_ratio) OVER (
                PARTITION BY gpu_i_profile 
                ORDER BY time_bucket 
                ROWS BETWEEN {rolling_window - 1} PRECEDING AND CURRENT ROW
            ) AS rolling_l2_mean,
            STDDEV_POP(l2_hit_ratio) OVER (
                PARTITION BY gpu_i_profile 
                ORDER BY time_bucket 
                ROWS BETWEEN {rolling_window - 1} PRECEDING AND CURRENT ROW
            ) AS rolling_l2_stddev
        FROM combined
        ORDER BY gpu_i_profile, time_bucket ASC
        """
        
        df = self._safe_query(query)
        return df

    def compute_efficiency_index(self,
                                     tables: list[str],
                                     start_time: str,
                                     end_time: str,
                                     selected: dict,
                                 time_bucket=TIME_BUCKET):
        """
        ⚙️ 6. Compute combined efficiency index.
        
        Efficiency Index = Overall Hit Ratio × GPU Utilization
        
        Shows which profiles maintain high efficiency under load.
        
        Returns:
          DataFrame with columns:
          - gpu_i_profile
          - avg_efficiency_index
          - avg_hit_ratio
          - avg_utilization
          - min_efficiency
          - max_efficiency
        """

        mig_table = tables[0] if len(tables) > 0 else "gpu_mig_telemetry_v1"
        cache_table = tables[1] if len(tables) > 1 else "gpu_cache_telemetry_v1"

        query = f"""
        WITH cache_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(cache_table, 'time')}) AS time_bucket,
                {get_columns(cache_table, 'gpu_index')},
                AVG(CAST({get_columns(cache_table, 'l1_hits')} AS FLOAT)) AS l1_hits,
                AVG(CAST({get_columns(cache_table, 'l1_misses')} AS FLOAT)) AS l1_misses,
                AVG(CAST({get_columns(cache_table, 'l2_hits')} AS FLOAT)) AS l2_hits,
                AVG(CAST({get_columns(cache_table, 'l2_misses')} AS FLOAT)) AS l2_misses
            FROM {cache_table}
            WHERE {get_columns(cache_table, 'gpu_index')} = {selected['gpu_index']}
                AND {get_columns(cache_table, 'time')} >= '{start_time}'
                AND {get_columns(cache_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket, {get_columns(cache_table, 'gpu_index')}
        ),
        mig_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(mig_table, 'time')}) AS time_bucket,
                {get_columns(mig_table, 'gpu_i_profile')},
                AVG(CASE WHEN {get_columns(mig_table, 'metric_id')} = 'GPU_UTILIZATION'
                    THEN CAST({get_columns(mig_table, 'value_bits')} AS FLOAT) END) AS MIG_UTILIZATION_PCT
            FROM {mig_table}
            WHERE {get_columns(mig_table, 'gpu_index')} = {selected['gpu_index']}
                AND {get_columns(mig_table, 'time')} >= '{start_time}'
                AND {get_columns(mig_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket, {get_columns(mig_table, 'gpu_i_profile')}
        ),
        efficiency_calc AS (
            SELECT
                mig_agg.gpu_i_profile,
                mig_agg.time_bucket,
                -- Overall hit ratio
                ((cache_agg.l1_hits + cache_agg.l2_hits) / 
                 NULLIF(cache_agg.l1_hits + cache_agg.l1_misses + cache_agg.l2_hits + cache_agg.l2_misses, 0)) AS hit_ratio,
                mig_agg.MIG_UTILIZATION_PCT / 100.0 AS utilization_ratio,
                -- Efficiency Index
                (((cache_agg.l1_hits + cache_agg.l2_hits) / 
                  NULLIF(cache_agg.l1_hits + cache_agg.l1_misses + cache_agg.l2_hits + cache_agg.l2_misses, 0)) 
                 * (mig_agg.MIG_UTILIZATION_PCT / 100.0)) AS efficiency_index
            FROM mig_agg
            INNER JOIN cache_agg
                ON mig_agg.time_bucket = cache_agg.time_bucket
            WHERE (cache_agg.l1_hits + cache_agg.l1_misses) > 0
              AND mig_agg.MIG_UTILIZATION_PCT IS NOT NULL
        )
        SELECT
            gpu_i_profile,
            AVG(efficiency_index) AS avg_efficiency_index,
            AVG(hit_ratio) AS avg_hit_ratio,
            AVG(utilization_ratio) AS avg_utilization,
            MIN(efficiency_index) AS min_efficiency,
            MAX(efficiency_index) AS max_efficiency,
            STDDEV_POP(efficiency_index) AS stddev_efficiency,
            COUNT(*) AS sample_count
        FROM efficiency_calc
        GROUP BY gpu_i_profile
        ORDER BY avg_efficiency_index DESC
        """
        
        df = self._safe_query(query)
        return df

    def compute_misses_per_memory_utilization(
            self,
            tables: list[str],
            start_time: str,
            end_time: str,
            selected: dict,
            time_bucket=TIME_BUCKET
        ):
        """
        🧠 7. Analyze cache misses relative to memory utilization.

        Shows if higher memory usage correlates with proportionally higher
        cache misses, indicating memory pressure on smaller profiles.

        Returns:
        DataFrame with columns:
        - gpu_i_profile
        - MIG_MEMORY_UTIL_PCT
        - total_cache_misses (L1 + L2)
        - l1_misses
        - l2_misses
        - misses_per_util_pct
        - time_bucket
        """

        mig_table = tables[0] if len(tables) > 0 else "gpu_mig_telemetry_v1"
        cache_table = tables[1] if len(tables) > 1 else "gpu_cache_telemetry_v1"

        query = f"""
        WITH cache_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(cache_table, 'time')}) AS time_bucket,
                {get_columns(cache_table, 'gpu_index')},
                AVG(CAST({get_columns(cache_table, 'l1_hits')} AS FLOAT)) AS l1_hits,
                AVG(CAST({get_columns(cache_table, 'l1_misses')} AS FLOAT)) AS l1_misses,
                AVG(CAST({get_columns(cache_table, 'l2_hits')} AS FLOAT)) AS l2_hits,
                AVG(CAST({get_columns(cache_table, 'l2_misses')} AS FLOAT)) AS l2_misses
            FROM {cache_table}
            WHERE {get_columns(cache_table, 'gpu_index')} = {selected['gpu_index']}
                AND {get_columns(cache_table, 'time')} >= '{start_time}'
                AND {get_columns(cache_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket, {get_columns(cache_table, 'gpu_index')}
        ),
        mig_agg AS (
            SELECT
                date_bin_gapfill('{time_bucket}', {get_columns(mig_table, 'time')}) AS time_bucket,
                {get_columns(mig_table, 'gpu_i_profile')},
                AVG(CASE WHEN {get_columns(mig_table, 'metric_id')} = 'MEMORY_UTILIZATION'
                    THEN CAST({get_columns(mig_table, 'value_bits')} AS FLOAT) END) AS MIG_MEMORY_UTIL_PCT
            FROM {mig_table}
            WHERE {get_columns(mig_table, 'gpu_index')} = {selected['gpu_index']}
                AND {get_columns(mig_table, 'time')} >= '{start_time}'
                AND {get_columns(mig_table, 'time')} <= '{end_time}'
            GROUP BY time_bucket, {get_columns(mig_table, 'gpu_i_profile')}
        )
        SELECT
            mig_agg.gpu_i_profile,
            mig_agg.time_bucket,
            mig_agg.MIG_MEMORY_UTIL_PCT,
            cache_agg.l1_misses,
            cache_agg.l2_misses,
            (cache_agg.l1_misses + cache_agg.l2_misses) AS total_cache_misses,
            CASE 
                WHEN mig_agg.MIG_MEMORY_UTIL_PCT > 0
                THEN (cache_agg.l1_misses + cache_agg.l2_misses) / mig_agg.MIG_MEMORY_UTIL_PCT
                ELSE NULL
            END AS misses_per_util_pct
        FROM mig_agg
        INNER JOIN cache_agg
            ON mig_agg.time_bucket = cache_agg.time_bucket
        WHERE mig_agg.MIG_MEMORY_UTIL_PCT IS NOT NULL
        AND (cache_agg.l1_misses + cache_agg.l2_misses) > 0
        ORDER BY mig_agg.gpu_i_profile, mig_agg.MIG_MEMORY_UTIL_PCT ASC
        """

        df = self._safe_query(query)
        return df
