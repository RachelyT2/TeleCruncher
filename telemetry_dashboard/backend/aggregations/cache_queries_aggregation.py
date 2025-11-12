"""
GPU Cache Telemetry Aggregation
Fetches and aggregates cache metrics directly from InfluxDB
Place in: telemetry_dashboard/backend/aggregations/cache_queries_aggregation.py
"""

import pandas as pd
from telemetry_dashboard.backend.core.db_connector import InfluxDBConnector as InfluxReader
from telemetry_dashboard.backend.config import get_columns


class CacheQueriesAggregation:
    """
    Aggregations for GPU Cache Telemetry.
    All queries fetch directly from InfluxDB with SQL-based processing.
    """

    def __init__(self):
        self.reader = InfluxReader()

    def get_available_metrics(self):
        """Get all available cache metric types"""
        return ["l1_hits", "l1_misses", "l1_evictions", "l1_bytes",
                "l2_hits", "l2_misses", "l2_evictions", "l2_bytes"]

    def get_available_gpus(self):
        """Get list of available GPU indices"""
        query = f"""
        SELECT DISTINCT {get_columns('gpu_cache_telemetry_v1', 'gpu_index')} AS gpu_index
        FROM gpu_cache_telemetry_v1
        WHERE {get_columns('gpu_cache_telemetry_v1', 'gpu_index')} IS NOT NULL
        ORDER BY gpu_index ASC
        """
        df = self.reader.query(query)
        return sorted(df['gpu_index'].dropna().astype(int).tolist()) if not df.empty else []

    def get_available_scopes(self):
        """Get list of available scopes"""
        query = f"""
        SELECT DISTINCT {get_columns('gpu_cache_telemetry_v1', 'scope')} AS scope
        FROM gpu_cache_telemetry_v1
        WHERE {get_columns('gpu_cache_telemetry_v1', 'scope')} IS NOT NULL
        ORDER BY scope ASC
        """
        df = self.reader.query(query)
        return sorted(df['scope'].dropna().astype(str).tolist()) if not df.empty else []

    # --- TAB 1: Time Series ---
    def compute_tab1_timeseries(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        table = table[0] if isinstance(table, list) else table
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}" if 'gpu_index' in selected else ""
        scope_filter = f"AND {get_columns(table,'scope')} = '{selected['scope']}'" if 'scope' in selected and selected['scope'] else ""
        metrics = ['l1_hits','l1_misses','l1_evictions','l1_bytes','l2_hits','l2_misses','l2_evictions','l2_bytes']
        metrics_select = ", ".join([f"AVG(CAST({get_columns(table, m)} AS FLOAT)) AS {m}" for m in metrics])

        query = f"""
        SELECT date_bin('{time_bucket}', {get_columns(table,'time')}) AS time,
               {get_columns(table,'gpu_index')} AS gpu_index,
               {get_columns(table,'scope')} AS scope,
               {metrics_select}
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}'
          {gpu_filter} {scope_filter}
        GROUP BY time, gpu_index, scope
        ORDER BY time ASC
        """
        return self.reader.query(query)

    # --- TAB 2: Hit Rates ---
    def compute_tab2_hit_rates(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        table = table[0] if isinstance(table, list) else table
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}" if 'gpu_index' in selected else ""
        l1_hits = get_columns(table,'l1_hits'); l1_misses = get_columns(table,'l1_misses')
        l2_hits = get_columns(table,'l2_hits'); l2_misses = get_columns(table,'l2_misses')

        query = f"""
        SELECT {get_columns(table,'scope')} AS scope,
               {get_columns(table,'gpu_index')} AS gpu_index,
               SUM(CAST({l1_hits} AS FLOAT)) AS l1_hits_total,
               SUM(CAST({l1_misses} AS FLOAT)) AS l1_misses_total,
               SUM(CAST({l2_hits} AS FLOAT)) AS l2_hits_total,
               SUM(CAST({l2_misses} AS FLOAT)) AS l2_misses_total,
               CAST(SUM(CAST({l1_hits} AS FLOAT)) AS FLOAT) / NULLIF(SUM(CAST({l1_hits} AS FLOAT)) + SUM(CAST({l1_misses} AS FLOAT)), 0) AS l1_hit_rate,
               CAST(SUM(CAST({l2_hits} AS FLOAT)) AS FLOAT) / NULLIF(SUM(CAST({l2_hits} AS FLOAT)) + SUM(CAST({l2_misses} AS FLOAT)), 0) AS l2_hit_rate
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}' {gpu_filter}
        GROUP BY scope, gpu_index
        HAVING SUM(CAST({l1_hits} AS FLOAT)) + SUM(CAST({l1_misses} AS FLOAT)) > 0
        ORDER BY scope, gpu_index
        """
        return self.reader.query(query)

    # --- TAB 3: Bytes ---
    def compute_tab3_bytes(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        table = table[0] if isinstance(table, list) else table
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}" if 'gpu_index' in selected else ""
        l1_bytes = get_columns(table,'l1_bytes'); l2_bytes = get_columns(table,'l2_bytes')

        query = f"""
        SELECT {get_columns(table,'scope')} AS scope,
               {get_columns(table,'gpu_index')} AS gpu_index,
               AVG(CAST({l1_bytes} AS FLOAT)) AS l1_bytes_avg,
               AVG(CAST({l2_bytes} AS FLOAT)) AS l2_bytes_avg,
               AVG(CAST({l1_bytes} AS FLOAT)) + AVG(CAST({l2_bytes} AS FLOAT)) AS total_bytes_avg
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}' {gpu_filter}
        GROUP BY scope, gpu_index
        ORDER BY total_bytes_avg DESC
        """
        return self.reader.query(query)

    # --- TAB 4: Heatmap ---
    def compute_tab4_heatmap(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        table = table[0] if isinstance(table, list) else table
        metric = selected.get('metric','l1_hit_rate')
        l1_hits = get_columns(table,'l1_hits'); l1_misses = get_columns(table,'l1_misses')
        l2_hits = get_columns(table,'l2_hits'); l2_misses = get_columns(table,'l2_misses')

        rate_calc = (f"CAST(SUM(CAST({l1_hits} AS FLOAT)) AS FLOAT)/NULLIF(SUM(CAST({l1_hits} AS FLOAT))+SUM(CAST({l1_misses} AS FLOAT)),0)"
                     if metric=='l1_hit_rate' else
                     f"CAST(SUM(CAST({l2_hits} AS FLOAT)) AS FLOAT)/NULLIF(SUM(CAST({l2_hits} AS FLOAT))+SUM(CAST({l2_misses} AS FLOAT)),0)")

        query = f"""
        SELECT {get_columns(table,'gpu_index')} AS gpu_index,
               {get_columns(table,'scope')} AS scope,
               {rate_calc} AS hit_rate
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}'
        GROUP BY gpu_index, scope
        HAVING {rate_calc} IS NOT NULL
        ORDER BY gpu_index, scope
        """
        return self.reader.query(query)

    # --- TAB 5: Evictions ---
    def compute_tab5_evictions(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        table = table[0] if isinstance(table, list) else table
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}" if 'gpu_index' in selected else ""
        scope_filter = f"AND {get_columns(table,'scope')} = '{selected['scope']}'" if 'scope' in selected and selected['scope'] else ""
        l1_evictions = get_columns(table,'l1_evictions'); l2_evictions = get_columns(table,'l2_evictions')

        query = f"""
        SELECT date_bin('{time_bucket}', {get_columns(table,'time')}) AS time,
               {get_columns(table,'scope')} AS scope,
               AVG(CAST({l1_evictions} AS FLOAT)) AS l1_evictions,
               AVG(CAST({l2_evictions} AS FLOAT)) AS l2_evictions
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}'
          {gpu_filter} {scope_filter}
        GROUP BY time, scope
        ORDER BY time ASC
        """
        return self.reader.query(query)

    # --- TAB 6: Radar ---
    def compute_tab6_radar(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        table = table[0] if isinstance(table, list) else table
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}" if 'gpu_index' in selected else ""
        metrics = ['l1_hits','l1_misses','l2_hits','l2_misses','l1_bytes','l2_bytes']
        metrics_select = ", ".join([f"AVG(CAST({get_columns(table,m)} AS FLOAT)) AS {m.upper()}" for m in metrics])
        hit_rates = (f"CAST(SUM(CAST({get_columns(table,'l1_hits')} AS FLOAT)) AS FLOAT)/NULLIF(SUM(CAST({get_columns(table,'l1_hits')} AS FLOAT))+SUM(CAST({get_columns(table,'l1_misses')} AS FLOAT)),0) AS L1_HIT_RATE,"
                     f"CAST(SUM(CAST({get_columns(table,'l2_hits')} AS FLOAT)) AS FLOAT)/NULLIF(SUM(CAST({get_columns(table,'l2_hits')} AS FLOAT))+SUM(CAST({get_columns(table,'l2_misses')} AS FLOAT)),0) AS L2_HIT_RATE")
        query = f"""
        SELECT {get_columns(table,'scope')} AS scope,
               {metrics_select},
               {hit_rates}
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}' {gpu_filter}
        GROUP BY scope
        """
        df = self.reader.query(query)
        if not df.empty and 'scope' in df.columns:
            df = df.set_index('scope')
        return df

    # --- TAB 7: Box Plot Distribution ---
    def compute_tab7_distribution(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        table = table[0] if isinstance(table, list) else table
        metric = selected.get('metric','l1_hits')
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}" if 'gpu_index' in selected else ""
        metric_col = get_columns(table, metric)

        query = f"""
        SELECT {get_columns(table,'time')} AS time,
               {get_columns(table,'scope')} AS scope,
               {metric_col} AS metric_value
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}'
          {gpu_filter} AND {metric_col} IS NOT NULL
        ORDER BY time ASC
        """
        return self.reader.query(query)
