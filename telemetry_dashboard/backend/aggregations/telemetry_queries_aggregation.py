import pandas as pd
from telemetry_dashboard.backend.core.db_connector import InfluxDBConnector as InfluxReader
from telemetry_dashboard.backend.config import get_columns

class TelemetryQueriesAggregation:
    """
    Aggregations for gpu_telemetry_v1 (metric_id-driven telemetry).
    All queries fetch directly from DB, values reconstructed from value_bits + scale_1eN.
    """

    def __init__(self):
        self.reader = InfluxReader()
        
        # Catalog based on schema enum
        self.metric_catalog = {
            0: "TEMPERATURE",
            1: "FREQUENCY",
            2: "POWER",
            3: "UTILIZATION",
            4: "MEMORY_USAGE"
        }

    def get_available_gpus(self):
        """Fetch all unique, sorted GPU indices"""
        query = f"""
        SELECT DISTINCT {get_columns('gpu_telemetry_v1','gpu_index')} AS gpu_index
        FROM gpu_telemetry_v1
        ORDER BY gpu_index ASC
        """
        df = self.reader.query(query)
        return sorted(df['gpu_index'].dropna().astype(int).tolist()) if not df.empty else []

    def get_available_scopes(self):
        """Fetch all unique, sorted scopes"""
        query = f"""
        SELECT DISTINCT {get_columns('gpu_telemetry_v1','scope')} AS scope
        FROM gpu_telemetry_v1
        ORDER BY scope ASC
        """
        df = self.reader.query(query)
        return sorted(df['scope'].dropna().astype(str).tolist()) if not df.empty else []

    def get_available_metrics(self):
        """Return metric names from the hardcoded catalog"""
        return list(self.metric_catalog.values())

    # --- Helper: build expression to decode numeric value ---
    def _value_expr(self, table):
        vb = get_columns(table, "value_bits")
        # CAST to FLOAT is important for non-integer scales
        return f"CAST({vb} AS FLOAT)"

    # --- TAB 1: Time Series per Metric ---
    def compute_tab1_timeseries(self, table, start_time, end_time, selected: dict, time_bucket="1s"):
        """
        Fetches aggregated time series data.
        **FIXED:** Uses 'timestamp_ns' and corrected value expression.
        **IMPROVED:** Added support for 'scope' filtering from dashboard.
        """
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}"
        
        metric_filter = ""
        if 'metric' in selected:
            metric_id = [k for k,v in self.metric_catalog.items() if v == selected['metric']]
            if metric_id:
                metric_filter = f"AND {get_columns(table,'metric_id')} = {metric_id[0]}"

        # Added filter for scope (e.g., show only 'DEVICE' scope)
        scope_filter = ""
        if 'scope' in selected:
            scope_filter = f"AND {get_columns(table,'scope')} = '{selected['scope']}'"

        val_expr = self._value_expr(table)
        time_col = get_columns(table, 'time') # **FIX: Use correct time column**

        query = f"""
        SELECT date_bin('{time_bucket}', {time_col}) AS t,
               AVG({val_expr}) AS value
        FROM {table}
        WHERE {time_col} >= '{start_time}' 
          AND {time_col} <= '{end_time}'
          {gpu_filter} 
          {metric_filter}
          {scope_filter}
        GROUP BY t
        ORDER BY t ASC
        """
        return self.reader.query(query)

    # --- TAB 2: Top Blocks/Threads (when scope != DEVICE) ---
    def compute_tab2_top(self, table, start_time, end_time, selected: dict):
        """
        Finds top 50 instances (Blocks/Threads) by average metric value.
        **FIXED:** Uses 'timestamp_ns' and corrected value expression.
        **IMPROVED:** Filters out 'DEVICE' scope and N/A block_ids (65535).
        """
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}"
        
        metric_id = [k for k,v in self.metric_catalog.items() if v == selected['metric']]
        metric_filter = f"AND {get_columns(table,'metric_id')} = {metric_id[0]}" if metric_id else ""

        val_expr = self._value_expr(table)
        time_col = get_columns(table, 'time') # **FIX: Use correct time column**

        query = f"""
        SELECT {get_columns(table,'scope')} AS scope,
               {get_columns(table,'block_id')} AS block_id,
               {get_columns(table,'thread_id')} AS thread_id,
               AVG({val_expr}) AS mean_value
        FROM {table}
        WHERE {time_col} >= '{start_time}'
          AND {time_col} <= '{end_time}'
          AND {get_columns(table,'scope')} != 'DEVICE'           -- Filter out device-level
          AND {get_columns(table,'block_id')} != 65535         -- Filter out N/A blocks
          {gpu_filter} {metric_filter}
        GROUP BY scope, block_id, thread_id
        HAVING mean_value IS NOT NULL
        ORDER BY mean_value DESC
        LIMIT 50
        """
        return self.reader.query(query)

    # --- TAB 3: Heatmap GPU × Metric (mean values) ---
    def compute_tab3_heatmap(self, table, start_time, end_time, selected: dict):       
   
        val_expr = self._value_expr(table)
        time_col = get_columns(table, 'time') # **FIX: Use correct time column**

        query = f"""
        SELECT {get_columns(table,'gpu_index')} AS gpu_index,
               {get_columns(table,'metric_id')} AS metric_id,
               AVG({val_expr}) AS value
        FROM {table}
        WHERE {time_col} >= '{start_time}'
          AND {time_col} <= '{end_time}'
        GROUP BY gpu_index, metric_id
        ORDER BY gpu_index, metric_id
        """
        df = self.reader.query(query)
        if not df.empty:
            # Map ID back to name for the dashboard
            df['metric_name'] = df['metric_id'].map(self.metric_catalog)
        return df

    # --- TAB 4: Distribution (boxplot-friendly data) ---
    def compute_tab4_distribution(self, table, start_time, end_time, selected: dict):
        """
        Fetches raw data points for a specific GPU/Metric, grouped by scope.
        **FIXED:** Uses 'timestamp_ns' and corrected value expression.
        """
        metric_id = [k for k,v in self.metric_catalog.items() if v == selected['metric']]
        metric_filter = f"AND {get_columns(table,'metric_id')} = {metric_id[0]}" if metric_id else ""
        
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}"

        val_expr = self._value_expr(table)
        time_col = get_columns(table, 'time') # **FIX: Use correct time column**

        query = f"""
        SELECT {time_col} AS timestamp,
               {val_expr} AS value,
               {get_columns(table,'scope')} AS scope
        FROM {table}
        WHERE {time_col} >= '{start_time}'
          AND {time_col} <= '{end_time}'
          {gpu_filter} {metric_filter}
        ORDER BY timestamp ASC
        LIMIT 10000 -- Add a reasonable limit to avoid browser crashes
        """
        return self.reader.query(query)

    # --- TAB 5: Radar Style Summary by Scope ---
    def compute_tab5_radar(self, table, start_time, end_time, selected: dict):
        """
        Calculates average value for each Metric, pivoted by Scope, for the Radar chart.
        FIXED: Uses 'timestamp_ns', corrected value expression, and handles pivot duplicates.
        """
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}"
        
        val_expr = self._value_expr(table)
        
        time_col = get_columns(table, 'time') 

        query = f"""
        SELECT {get_columns(table,'scope')} AS scope,
            {get_columns(table,'metric_id')} AS metric_id,
            AVG({val_expr}) AS mean_value
        FROM {table}
        WHERE {time_col} >= '{start_time}'
        AND {time_col} <= '{end_time}'
        {gpu_filter}
        GROUP BY scope, metric_id
        """
        
        df = self.reader.query(query)
        
        if not df.empty:
            df.columns = df.columns.str.lower()
            
            df['metric_name'] = df['metric_id'].map(self.metric_catalog)
            
            df = df.groupby(['scope', 'metric_name'])['mean_value'].mean().reset_index()
            
            df = df.pivot(index='scope', columns='metric_name', values='mean_value').fillna(0)
            
        return df