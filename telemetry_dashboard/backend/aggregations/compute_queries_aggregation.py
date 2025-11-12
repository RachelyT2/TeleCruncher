import pandas as pd
from telemetry_dashboard.backend.core.db_connector import InfluxDBConnector as InfluxReader
from telemetry_dashboard.backend.config import get_columns


class ComputeQueriesAggregation:
    """
    Aggregations for GPU Compute Efficiency Telemetry.
    All queries fetch directly from InfluxDB with SQL-based processing.
    """

    def __init__(self):
        self.reader = InfluxReader()

    def get_available_metrics(self):
        """Get all available compute metric types"""
        return ["GPU_UTILIZATION_PCT", "SM_OCCUPANCY_PCT", 
                "WARP_EXECUTION_EFFICIENCY_PCT", "SM_CLOCK_MHZ"]

    def get_available_gpus(self):
        """Get list of available GPU indices"""
        query = f"""
        SELECT DISTINCT {get_columns('gpu_compute_efficiency_v1', 'gpu_index')} AS gpu_index
        FROM gpu_compute_efficiency_v1
        WHERE {get_columns('gpu_compute_efficiency_v1', 'gpu_index')} IS NOT NULL
        ORDER BY gpu_index ASC
        """
        df = self.reader.query(query)
        return sorted(df['gpu_index'].dropna().astype(int).tolist()) if not df.empty else []

    def get_available_devices(self):
        """Get list of available device IDs"""
        query = f"""
        SELECT DISTINCT {get_columns('gpu_compute_efficiency_v1', 'device_id_ascii')} AS device_id
        FROM gpu_compute_efficiency_v1
        WHERE {get_columns('gpu_compute_efficiency_v1', 'device_id_ascii')} IS NOT NULL
        ORDER BY device_id ASC
        """
        df = self.reader.query(query)
        return sorted(df['device_id'].dropna().astype(str).tolist()) if not df.empty else []

    # --- TAB 1: Time Series ---
    def compute_tab1_timeseries(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        """Time series for a specific metric on a specific GPU"""
        table = table[0] if isinstance(table, list) else table
        
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}"
        metric_filter = f"AND {get_columns(table,'metric_id')} = '{selected['metric_id']}'"
        device_filter = f"AND {get_columns(table,'device_id_ascii')} = '{selected['device_id']}'" if 'device_id' in selected and selected['device_id'] else ""
        
        query = f"""
        SELECT date_bin('{time_bucket}', {get_columns(table,'timestamp_ns')}) AS time,
               {get_columns(table,'gpu_index')} AS gpu_index,
               {get_columns(table,'metric_id')} AS metric_id,
               {get_columns(table,'device_id_ascii')} AS device_id,
               AVG(CAST({get_columns(table,'value_float')} AS FLOAT)) AS value_float
        FROM {table}
        WHERE {get_columns(table,'timestamp_ns')} >= '{start_time}' 
          AND {get_columns(table,'timestamp_ns')} <= '{end_time}'
          {gpu_filter} {metric_filter} {device_filter}
        GROUP BY time, gpu_index, metric_id, device_id
        ORDER BY time ASC
        """
        return self.reader.query(query)

    # --- TAB 2: Efficiency Overview ---
    def compute_tab2_efficiency_overview(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        """Average efficiency metrics grouped by GPU"""
        table = table[0] if isinstance(table, list) else table
        
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}" if 'gpu_index' in selected else ""
        device_filter = f"AND {get_columns(table,'device_id_ascii')} = '{selected['device_id']}'" if 'device_id' in selected and selected['device_id'] else ""
        
        metric_id_col = get_columns(table, 'metric_id')
        value_col = get_columns(table, 'value_float')
        
        query = f"""
        SELECT {get_columns(table,'gpu_index')} AS gpu_index,
               {get_columns(table,'device_id_ascii')} AS device_id,
               AVG(CASE WHEN {metric_id_col} = 'GPU_UTILIZATION_PCT' 
                   THEN CAST({value_col} AS FLOAT) END) AS gpu_utilization_pct,
               AVG(CASE WHEN {metric_id_col} = 'SM_OCCUPANCY_PCT' 
                   THEN CAST({value_col} AS FLOAT) END) AS sm_occupancy_pct,
               AVG(CASE WHEN {metric_id_col} = 'WARP_EXECUTION_EFFICIENCY_PCT' 
                   THEN CAST({value_col} AS FLOAT) END) AS warp_execution_efficiency_pct,
               AVG(CASE WHEN {metric_id_col} = 'SM_CLOCK_MHZ' 
                   THEN CAST({value_col} AS FLOAT) END) AS sm_clock_mhz
        FROM {table}
        WHERE {get_columns(table,'timestamp_ns')} >= '{start_time}' 
          AND {get_columns(table,'timestamp_ns')} <= '{end_time}' {gpu_filter} {device_filter}
        GROUP BY gpu_index, device_id
        ORDER BY gpu_index
        """
        return self.reader.query(query)

    # --- TAB 3: Heatmap ---
    def compute_tab3_heatmap(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        """Heatmap of metric values across devices and GPUs"""
        table = table[0] if isinstance(table, list) else table
        
        metric_filter = f"AND {get_columns(table,'metric_id')} = '{selected['metric_id']}'"
        value_col = get_columns(table, 'value_float')
        
        query = f"""
        SELECT {get_columns(table,'gpu_index')} AS gpu_index,
               {get_columns(table,'device_id_ascii')} AS device_id,
               AVG(CAST({value_col} AS FLOAT)) AS avg_value
        FROM {table}
        WHERE {get_columns(table,'timestamp_ns')} >= '{start_time}' 
          AND {get_columns(table,'timestamp_ns')} <= '{end_time}' {metric_filter}
        GROUP BY gpu_index, device_id
        ORDER BY device_id, gpu_index
        """
        return self.reader.query(query)

    # --- TAB 4: Multi-Metric Comparison ---
    def compute_tab4_multi_metric(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        """Time series of all metrics for a specific GPU"""
        table = table[0] if isinstance(table, list) else table
        
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}"
        device_filter = f"AND {get_columns(table,'device_id_ascii')} = '{selected['device_id']}'" if 'device_id' in selected and selected['device_id'] else ""
        
        metric_id_col = get_columns(table, 'metric_id')
        value_col = get_columns(table, 'value_float')
        
        query = f"""
        SELECT date_bin('{time_bucket}', {get_columns(table,'timestamp_ns')}) AS time,
               AVG(CASE WHEN {metric_id_col} = 'GPU_UTILIZATION_PCT' 
                   THEN CAST({value_col} AS FLOAT) END) AS gpu_utilization_pct,
               AVG(CASE WHEN {metric_id_col} = 'SM_OCCUPANCY_PCT' 
                   THEN CAST({value_col} AS FLOAT) END) AS sm_occupancy_pct,
               AVG(CASE WHEN {metric_id_col} = 'WARP_EXECUTION_EFFICIENCY_PCT' 
                   THEN CAST({value_col} AS FLOAT) END) AS warp_execution_efficiency_pct,
               AVG(CASE WHEN {metric_id_col} = 'SM_CLOCK_MHZ' 
                   THEN CAST({value_col} AS FLOAT) END) AS sm_clock_mhz
        FROM {table}
        WHERE {get_columns(table,'timestamp_ns')} >= '{start_time}' 
          AND {get_columns(table,'timestamp_ns')} <= '{end_time}'
          {gpu_filter} {device_filter}
        GROUP BY time
        ORDER BY time ASC
        """
        return self.reader.query(query)

    # --- TAB 5: Clock & Performance ---
    def compute_tab5_clock_performance(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        """Clock speed time series for a specific GPU"""
        table = table[0] if isinstance(table, list) else table
        
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}"
        device_filter = f"AND {get_columns(table,'device_id_ascii')} = '{selected['device_id']}'" if 'device_id' in selected and selected['device_id'] else ""
        metric_filter = f"AND {get_columns(table,'metric_id')} = 'SM_CLOCK_MHZ'"
        
        query = f"""
        SELECT date_bin('{time_bucket}', {get_columns(table,'timestamp_ns')}) AS time,
               AVG(CAST({get_columns(table,'value_float')} AS FLOAT)) AS sm_clock_mhz
        FROM {table}
        WHERE {get_columns(table,'timestamp_ns')} >= '{start_time}' 
          AND {get_columns(table,'timestamp_ns')} <= '{end_time}'
          {gpu_filter} {device_filter} {metric_filter}
        GROUP BY time
        ORDER BY time ASC
        """
        return self.reader.query(query)

    # --- TAB 6: Efficiency Radar ---
    def compute_tab6_radar(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        """Radar chart data showing all metrics per GPU"""
        table = table[0] if isinstance(table, list) else table
        
        device_filter = f"AND {get_columns(table,'device_id_ascii')} = '{selected['device_id']}'" if 'device_id' in selected and selected['device_id'] else ""
        
        metric_id_col = get_columns(table, 'metric_id')
        value_col = get_columns(table, 'value_float')
        
        query = f"""
        SELECT {get_columns(table,'gpu_index')} AS gpu_index,
               AVG(CASE WHEN {metric_id_col} = 'GPU_UTILIZATION_PCT' 
                   THEN CAST({value_col} AS FLOAT) END) AS GPU_UTILIZATION_PCT,
               AVG(CASE WHEN {metric_id_col} = 'SM_OCCUPANCY_PCT' 
                   THEN CAST({value_col} AS FLOAT) END) AS SM_OCCUPANCY_PCT,
               AVG(CASE WHEN {metric_id_col} = 'WARP_EXECUTION_EFFICIENCY_PCT' 
                   THEN CAST({value_col} AS FLOAT) END) AS WARP_EXECUTION_EFFICIENCY_PCT
        FROM {table}
        WHERE {get_columns(table,'timestamp_ns')} >= '{start_time}' 
          AND {get_columns(table,'timestamp_ns')} <= '{end_time}' {device_filter}
        GROUP BY gpu_index
        ORDER BY gpu_index
        """
        df = self.reader.query(query)
        if not df.empty and 'gpu_index' in df.columns:
            df = df.set_index('gpu_index')
        return df

    # --- TAB 7: Distribution Analysis ---
    def compute_tab7_distribution(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        """Distribution of metric values across time for box/violin plots"""
        table = table[0] if isinstance(table, list) else table
        
        metric_filter = f"AND {get_columns(table,'metric_id')} = '{selected['metric_id']}'"
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}" if 'gpu_index' in selected else ""
        
        query = f"""
        SELECT {get_columns(table,'timestamp_ns')} AS time,
               {get_columns(table,'gpu_index')} AS gpu_index,
               {get_columns(table,'device_id_ascii')} AS device_id,
               CAST({get_columns(table,'value_float')} AS FLOAT) AS value_float
        FROM {table}
        WHERE {get_columns(table,'timestamp_ns')} >= '{start_time}' 
          AND {get_columns(table,'timestamp_ns')} <= '{end_time}'
          {metric_filter} {gpu_filter}
        ORDER BY time ASC
        """
        return self.reader.query(query)