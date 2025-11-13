import pandas as pd
from telemetry_dashboard.backend.core.db_connector import InfluxDBConnector as InfluxReader
from telemetry_dashboard.backend.config import get_columns


class EdcQueriesAggregation:
    """
    Aggregations for GPU EDC (Error Detection and Correction) Telemetry.
    All queries fetch directly from InfluxDB with SQL-based processing.
    """

    def __init__(self):
        self.reader = InfluxReader()

    def get_available_error_categories(self):
        """Get all available error categories"""
        query = f"""
        SELECT DISTINCT {get_columns('gpu_edc_telemetry_v1', 'error_category')} AS error_category
        FROM gpu_edc_telemetry_v1
        WHERE {get_columns('gpu_edc_telemetry_v1', 'error_category')} IS NOT NULL
        ORDER BY error_category ASC
        """
        df = self.reader.query(query)
        return sorted(df['error_category'].dropna().astype(str).tolist()) if not df.empty else []

    def get_available_severities(self):
        """Get list of available error severities"""
        query = f"""
        SELECT DISTINCT {get_columns('gpu_edc_telemetry_v1', 'error_severity')} AS error_severity
        FROM gpu_edc_telemetry_v1
        WHERE {get_columns('gpu_edc_telemetry_v1', 'error_severity')} IS NOT NULL
        ORDER BY error_severity ASC
        """
        df = self.reader.query(query)
        return sorted(df['error_severity'].dropna().astype(str).tolist()) if not df.empty else []

    def get_available_gpus(self):
        """Get list of available GPU indices"""
        query = f"""
        SELECT DISTINCT {get_columns('gpu_edc_telemetry_v1', 'gpu_index')} AS gpu_index
        FROM gpu_edc_telemetry_v1
        WHERE {get_columns('gpu_edc_telemetry_v1', 'gpu_index')} IS NOT NULL
        ORDER BY gpu_index ASC
        """
        df = self.reader.query(query)
        return sorted(df['gpu_index'].dropna().astype(int).tolist()) if not df.empty else []

    def get_available_memory_locations(self):
        """Get list of available memory locations"""
        query = f"""
        SELECT DISTINCT {get_columns('gpu_edc_telemetry_v1', 'memory_location')} AS memory_location
        FROM gpu_edc_telemetry_v1
        WHERE {get_columns('gpu_edc_telemetry_v1', 'memory_location')} IS NOT NULL
        ORDER BY memory_location ASC
        """
        df = self.reader.query(query)
        return sorted(df['memory_location'].dropna().astype(str).tolist()) if not df.empty else []

    # --- TAB 1: Time Series ---
    def compute_tab1_timeseries(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        table = table[0] if isinstance(table, list) else table
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}" if 'gpu_index' in selected else ""
        category_filter = f"AND {get_columns(table,'error_category')} = '{selected['error_category']}'" if 'error_category' in selected and selected['error_category'] else ""
        severity_filter = f"AND {get_columns(table,'error_severity')} = '{selected['error_severity']}'" if 'error_severity' in selected and selected['error_severity'] else ""

        query = f"""
        SELECT date_bin('{time_bucket}', {get_columns(table,'time')}) AS time,
               {get_columns(table,'gpu_index')} AS gpu_index,
               {get_columns(table,'error_category')} AS error_category,
               {get_columns(table,'error_severity')} AS error_severity,
               SUM(CAST({get_columns(table,'error_count')} AS FLOAT)) AS error_count
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}'
          {gpu_filter} {category_filter} {severity_filter}
        GROUP BY time, gpu_index, error_category, error_severity
        ORDER BY time ASC
        """
        return self.reader.query(query)

    # --- TAB 2: Error Distribution by Category ---
    def compute_tab2_error_by_category(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        table = table[0] if isinstance(table, list) else table
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}" if 'gpu_index' in selected else ""

        query = f"""
        SELECT {get_columns(table,'error_category')} AS error_category,
               {get_columns(table,'gpu_index')} AS gpu_index,
               SUM(CAST({get_columns(table,'error_count')} AS FLOAT)) AS total_errors
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}' {gpu_filter}
        GROUP BY error_category, gpu_index
        ORDER BY total_errors DESC
        """
        return self.reader.query(query)

    # --- TAB 3: Error Distribution by Severity ---
    def compute_tab3_error_by_severity(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        table = table[0] if isinstance(table, list) else table
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}" if 'gpu_index' in selected else ""

        query = f"""
        SELECT {get_columns(table,'error_severity')} AS error_severity,
               {get_columns(table,'error_category')} AS error_category,
               SUM(CAST({get_columns(table,'error_count')} AS FLOAT)) AS total_errors
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}' {gpu_filter}
        GROUP BY error_severity, error_category
        ORDER BY total_errors DESC
        """
        return self.reader.query(query)

    # --- TAB 4: Heatmap ---
    def compute_tab4_heatmap(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        table = table[0] if isinstance(table, list) else table

        query = f"""
        SELECT {get_columns(table,'gpu_index')} AS gpu_index,
               {get_columns(table,'error_category')} AS error_category,
               SUM(CAST({get_columns(table,'error_count')} AS FLOAT)) AS total_errors
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}'
        GROUP BY gpu_index, error_category
        HAVING SUM(CAST({get_columns(table,'error_count')} AS FLOAT)) > 0
        ORDER BY gpu_index, error_category
        """
        return self.reader.query(query)

    # --- TAB 5: Memory Location Analysis ---
    def compute_tab5_memory_location(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        table = table[0] if isinstance(table, list) else table
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}" if 'gpu_index' in selected else ""

        query = f"""
        SELECT {get_columns(table,'memory_location')} AS memory_location,
               {get_columns(table,'error_category')} AS error_category,
               SUM(CAST({get_columns(table,'error_count')} AS FLOAT)) AS total_errors
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}' 
          {gpu_filter}
          AND {get_columns(table,'memory_location')} IS NOT NULL
        GROUP BY memory_location, error_category
        ORDER BY total_errors DESC
        """
        return self.reader.query(query)

    # --- TAB 6: Radar Chart ---
    def compute_tab6_radar(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        table = table[0] if isinstance(table, list) else table
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}" if 'gpu_index' in selected else ""

        query = f"""
        SELECT {get_columns(table,'error_category')} AS error_category,
               SUM(CAST({get_columns(table,'error_count')} AS FLOAT)) AS total_errors
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}' {gpu_filter}
        GROUP BY error_category
        """
        df = self.reader.query(query)
        if not df.empty and 'error_category' in df.columns:
            df = df.set_index('error_category')
        return df

    # --- TAB 7: Box Plot Distribution ---
    def compute_tab7_distribution(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        table = table[0] if isinstance(table, list) else table
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}" if 'gpu_index' in selected else ""
        error_count_col = get_columns(table, 'error_count')

        query = f"""
        SELECT {get_columns(table,'time')} AS time,
               {get_columns(table,'error_category')} AS error_category,
               {error_count_col} AS error_count_value
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}'
          {gpu_filter} AND {error_count_col} IS NOT NULL
        ORDER BY time ASC
        """
        return self.reader.query(query)