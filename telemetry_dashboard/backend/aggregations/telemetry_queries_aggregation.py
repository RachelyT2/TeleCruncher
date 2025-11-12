import pandas as pd
from telemetry_dashboard.backend.core.db_connector import InfluxDBConnector as InfluxReader
from telemetry_dashboard.backend.config import get_columns

class TelemetryQueriesAggregation:

    def __init__(self):
        self.reader = InfluxReader()

    def get_available_metrics(self):
        """Get all available metric types"""
        query = f"""
        SELECT DISTINCT {get_columns('gpu_telemetry_v1', 'metric_id')} AS metric_id
        FROM gpu_telemetry_v1
        WHERE {get_columns('gpu_telemetry_v1', 'metric_id')} IS NOT NULL
        ORDER BY metric_id ASC
        """
        df = self.reader.query(query)
        return sorted(df['metric_id'].dropna().astype(str).tolist()) if not df.empty else []

    def get_available_gpus(self):
        """Get list of available GPU indices"""
        query = f"""
        SELECT DISTINCT {get_columns('gpu_telemetry_v1', 'gpu_index')} AS gpu_index
        FROM gpu_telemetry_v1
        WHERE {get_columns('gpu_telemetry_v1', 'gpu_index')} IS NOT NULL
        ORDER BY gpu_index ASC
        """
        df = self.reader.query(query)
        return sorted(df['gpu_index'].dropna().astype(int).tolist()) if not df.empty else []

    def get_available_scopes(self):
        """Get list of available scopes"""
        query = f"""
        SELECT DISTINCT {get_columns('gpu_telemetry_v1', 'scope')} AS scope
        FROM gpu_telemetry_v1
        WHERE {get_columns('gpu_telemetry_v1', 'scope')} IS NOT NULL
        ORDER BY scope ASC
        """
        df = self.reader.query(query)
        return sorted(df['scope'].dropna().astype(str).tolist()) if not df.empty else []


    def _decode_value(self, value_bits):
        return f"CAST({value_bits} AS FLOAT)"

    def compute_tab1_timeseries(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        """Time series of selected metric across GPUs or specific GPU"""
        table = table[0] if isinstance(table, list) else table

        metric_filter = f"AND {get_columns(table,'metric_id')} = '{selected['metric_id']}'" if 'metric_id' in selected else ""
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}" if 'gpu_index' in selected else ""
        scope_filter = f"AND {get_columns(table,'scope')} = '{selected['scope']}'" if 'scope' in selected and selected['scope'] else ""

        value_bits = get_columns(table, 'value_bits')
        decoded_value = self._decode_value(value_bits)

        query = f"""
        SELECT date_bin('{time_bucket}', {get_columns(table,'time')}) AS time,
               {get_columns(table,'gpu_index')} AS gpu_index,
               {get_columns(table,'metric_id')} AS metric_id,
               AVG({decoded_value}) AS value
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}'
          {metric_filter} {gpu_filter} {scope_filter}
        GROUP BY time, gpu_index, metric_id
        ORDER BY time ASC
        """
        return self.reader.query(query)

    def compute_tab2_compare_gpus(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        """Compare selected metric across all GPUs"""
        table = table[0] if isinstance(table, list) else table

        metric_filter = f"AND {get_columns(table,'metric_id')} = '{selected['metric_id']}'" if 'metric_id' in selected else ""
        scope_filter = f"AND {get_columns(table,'scope')} = '{selected.get('scope', 'THREAD')}'"

        value_bits = get_columns(table, 'value_bits')
        decoded_value = self._decode_value(value_bits)

        query = f"""
        SELECT date_bin('{time_bucket}', {get_columns(table,'time')}) AS time,
               {get_columns(table,'gpu_index')} AS gpu_index,
               AVG({decoded_value}) AS value
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}'
          {metric_filter} {scope_filter}
        GROUP BY time, gpu_index
        ORDER BY time ASC, gpu_index ASC
        """
        return self.reader.query(query)

    def compute_tab3_statistics(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        """Statistical summary by GPU and metric"""
        table = table[0] if isinstance(table, list) else table

        metric_filter = f"AND {get_columns(table,'metric_id')} = '{selected['metric_id']}'" if 'metric_id' in selected else ""
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}" if 'gpu_index' in selected else ""

        value_bits = get_columns(table, 'value_bits')
        decoded_value = self._decode_value(value_bits)

        query = f"""
        SELECT {get_columns(table,'gpu_index')} AS gpu_index,
               {get_columns(table,'metric_id')} AS metric_id,
               AVG({decoded_value}) AS avg_value,
               MIN({decoded_value}) AS min_value,
               MAX({decoded_value}) AS max_value,
               STDDEV({decoded_value}) AS stddev_value,
               COUNT(*) AS sample_count
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}'
          {metric_filter} {gpu_filter}
        GROUP BY gpu_index, metric_id
        ORDER BY gpu_index, metric_id
        """
        return self.reader.query(query)

    def compute_tab4_heatmap(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        """Heatmap of metric values across GPUs and time"""
        table = table[0] if isinstance(table, list) else table

        metric_filter = f"AND {get_columns(table,'metric_id')} = '{selected['metric_id']}'" if 'metric_id' in selected else ""

        value_bits = get_columns(table, 'value_bits')
        decoded_value = self._decode_value(value_bits)

        query = f"""
        SELECT date_bin('{time_bucket}', {get_columns(table,'time')}) AS time,
               {get_columns(table,'gpu_index')} AS gpu_index,
               AVG({decoded_value}) AS value
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}'
          {metric_filter}
        GROUP BY time, gpu_index
        ORDER BY time, gpu_index
        """
        return self.reader.query(query)

    def compute_tab5_distribution(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        """Distribution analysis (box plot data) per GPU"""
        table = table[0] if isinstance(table, list) else table

        metric_filter = f"AND {get_columns(table,'metric_id')} = '{selected['metric_id']}'" if 'metric_id' in selected else ""
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}" if 'gpu_index' in selected else ""

        value_bits = get_columns(table, 'value_bits')
        decoded_value = self._decode_value(value_bits)

        query = f"""
        SELECT {get_columns(table,'time')} AS time,
               {get_columns(table,'gpu_index')} AS gpu_index,
               {decoded_value} AS metric_value
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}'
          {metric_filter} {gpu_filter}
        ORDER BY time ASC
        """
        return self.reader.query(query)

    def compute_tab6_multimetric(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        """Multiple metrics comparison for a single GPU"""
        table = table[0] if isinstance(table, list) else table

        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}" if 'gpu_index' in selected else ""
        scope_filter = f"AND {get_columns(table,'scope')} = '{selected.get('scope', 'THREAD')}'"


        value_bits = get_columns(table, 'value_bits')
        decoded_value = self._decode_value(value_bits)

        query = f"""
        SELECT date_bin('{time_bucket}', {get_columns(table,'time')}) AS time,
               {get_columns(table,'metric_id')} AS metric_id,
               AVG({decoded_value}) AS value
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}'
          {gpu_filter} {scope_filter}
        GROUP BY time, metric_id
        ORDER BY time ASC
        """
        return self.reader.query(query)

    def compute_tab7_scope_breakdown(self, table, start_time, end_time, selected: dict, time_bucket='1s'):
        """Breakdown by scope (DEVICE/BLOCK/THREAD) for selected metric and GPU"""
        table = table[0] if isinstance(table, list) else table

        metric_filter = f"AND {get_columns(table,'metric_id')} = '{selected['metric_id']}'" if 'metric_id' in selected else ""
        gpu_filter = f"AND {get_columns(table,'gpu_index')} = {int(selected['gpu_index'])}" if 'gpu_index' in selected else ""

        value_bits = get_columns(table, 'value_bits')
        decoded_value = self._decode_value(value_bits)

        query = f"""
        SELECT date_bin('{time_bucket}', {get_columns(table,'time')}) AS time,
               {get_columns(table,'scope')} AS scope,
               AVG({decoded_value}) AS value
        FROM {table}
        WHERE {get_columns(table,'time')} >= '{start_time}' AND {get_columns(table,'time')} <= '{end_time}'
          {metric_filter} {gpu_filter}
        GROUP BY time, scope
        ORDER BY time ASC
        """
        return self.reader.query(query)
