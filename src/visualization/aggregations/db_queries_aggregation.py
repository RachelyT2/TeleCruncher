import os
import sys
import pandas as pd
from src.visualization.aggregations.mig_aggregations import MigAggregations
from src.utils.decorators import measure_performance_streaming, auto_streaming_wrapper
from src.io.influx_reader import InfluxReader


class DBQueriesAggregation(MigAggregations):
    """
    Aggregations fetched directly from InfluxDB 3 instead of local DataFrame.
    Each function queries InfluxDB and returns a pandas DataFrame.
    All processing is done in SQL queries.
    """

    def __init__(self):
        super().__init__()
        self.reader = InfluxReader()

    # 1. Tab1: Time-Bucketed Aggregation
    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab1_agg(self, metric, gpu, profile=None, time_bucket='5s'):
        """
        Equivalent to:
        - Filter by metric and GPU
        - Optional filter by profile
        - Group by time bucket and instance_key
        - Compute mean of value_numeric
        """
        profile_filter = f"AND gpu_i_profile = '{profile}'" if profile else ""
        query = f"""
        SELECT
            date_bin('{time_bucket}', time) AS time,
            gpu_i_profile || '_id_' || gpu_i_id AS instance_key,
            AVG(CAST(value_bits AS FLOAT)) AS value_numeric
        FROM gpu_mig_telemetry_v1
        WHERE metric_id = '{metric}'
          AND gpu_index = {int(gpu)}
          {profile_filter}
        GROUP BY time, gpu_i_profile, gpu_i_id
        ORDER BY time ASC
        """
        return self.reader.query(query)

    # 2. Tab2: Efficiency (GPU Util / Power)
    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab2_efficiency(self, selected_gpu):
        """
        Equivalent to:
        - Filter by GPU(s)
        - Pivot by metric_id
        - Compute mean for GPU_UTILIZATION and POWER_USAGE
        - Calculate efficiency = GPU_UTILIZATION / POWER_USAGE
        """
        gpu_filter = (
            f"gpu_index IN ({','.join(map(str, selected_gpu))})"
            if isinstance(selected_gpu, (list, tuple, set))
            else f"gpu_index = {int(selected_gpu)}"
        )
        query = f"""
        SELECT
            gpu_i_profile,
            gpu_i_id,
            AVG(CASE WHEN metric_id = 'GPU_UTILIZATION' THEN CAST(value_bits AS FLOAT) END) AS GPU_UTILIZATION,
            AVG(CASE WHEN metric_id = 'POWER_USAGE' THEN CAST(value_bits AS FLOAT) END) AS POWER_USAGE,
            AVG(CASE WHEN metric_id = 'GPU_UTILIZATION' THEN CAST(value_bits AS FLOAT) END) /
            NULLIF(AVG(CASE WHEN metric_id = 'POWER_USAGE' THEN CAST(value_bits AS FLOAT) END), 0) AS efficiency
        FROM gpu_mig_telemetry_v1
        WHERE {gpu_filter}
          AND metric_id IN ('GPU_UTILIZATION', 'POWER_USAGE')
        GROUP BY gpu_i_profile, gpu_i_id
        HAVING AVG(CASE WHEN metric_id = 'GPU_UTILIZATION' THEN CAST(value_bits AS FLOAT) END) IS NOT NULL
           AND AVG(CASE WHEN metric_id = 'POWER_USAGE' THEN CAST(value_bits AS FLOAT) END) IS NOT NULL
        """
        return self.reader.query(query)

    # 3. Tab3: Wide format (GPU_UTIL + TEMPERATURE)
    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab3_wide(self, selected_gpu, time_bucket='1s'):
        """
        Equivalent to:
        - Filter by GPU
        - Floor time to bucket
        - Pivot by metric_id to get GPU_UTILIZATION and TEMPERATURE
        - Drop rows with NULL values (using HAVING in SQL)
        """
        query = f"""
        SELECT
            date_bin('{time_bucket}', time) AS time,
            gpu_i_profile,
            gpu_i_id,
            gpu_index,
            AVG(CASE WHEN metric_id = 'GPU_UTILIZATION' THEN CAST(value_bits AS FLOAT) END) AS GPU_UTILIZATION,
            AVG(CASE WHEN metric_id = 'TEMPERATURE' THEN CAST(value_bits AS FLOAT) END) AS TEMPERATURE
        FROM gpu_mig_telemetry_v1
        WHERE gpu_index = {int(selected_gpu)}
          AND metric_id IN ('GPU_UTILIZATION', 'TEMPERATURE')
        GROUP BY time, gpu_i_profile, gpu_i_id, gpu_index
        HAVING AVG(CASE WHEN metric_id = 'GPU_UTILIZATION' THEN CAST(value_bits AS FLOAT) END) IS NOT NULL
           AND AVG(CASE WHEN metric_id = 'TEMPERATURE' THEN CAST(value_bits AS FLOAT) END) IS NOT NULL
        ORDER BY time ASC
        """
        return self.reader.query(query)

    # 4. Tab5: Wide format (MEMORY_UTIL + POWER_USAGE)
    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab5_wide(self, gpu_index, time_bucket='1s'):
        """
        Equivalent to:
        - Filter by GPU
        - Floor time to bucket
        - Pivot by metric_id to get MEMORY_UTILIZATION and POWER_USAGE
        - Drop rows with NULL values
        """
        query = f"""
        SELECT
            date_bin('{time_bucket}', time) AS time,
            gpu_i_profile,
            gpu_i_id,
            AVG(CASE WHEN metric_id = 'MEMORY_UTILIZATION' THEN CAST(value_bits AS FLOAT) END) AS MEMORY_UTILIZATION,
            AVG(CASE WHEN metric_id = 'POWER_USAGE' THEN CAST(value_bits AS FLOAT) END) AS POWER_USAGE
        FROM gpu_mig_telemetry_v1
        WHERE gpu_index = {int(gpu_index)}
          AND metric_id IN ('MEMORY_UTILIZATION', 'POWER_USAGE')
        GROUP BY time, gpu_i_profile, gpu_i_id
        HAVING AVG(CASE WHEN metric_id = 'MEMORY_UTILIZATION' THEN CAST(value_bits AS FLOAT) END) IS NOT NULL
           AND AVG(CASE WHEN metric_id = 'POWER_USAGE' THEN CAST(value_bits AS FLOAT) END) IS NOT NULL
        ORDER BY time ASC
        """
        return self.reader.query(query)

    # 5. Tab6: Heatmap
    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab6_heatmap(self, metric):
        """
        Equivalent to:
        - Filter by metric
        - Group by GPU and profile
        - Compute mean value
        """
        query = f"""
        SELECT
            gpu_index,
            gpu_i_profile,
            AVG(CAST(value_bits AS FLOAT)) AS value_numeric
        FROM gpu_mig_telemetry_v1
        WHERE metric_id = '{metric}'
        GROUP BY gpu_index, gpu_i_profile
        ORDER BY gpu_index, gpu_i_profile
        """
        return self.reader.query(query)

    # 6. Tab7: Radar chart
    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab7_radar(self, selected_gpu):
        """
        Equivalent to:
        - Filter by GPU
        - Group by profile and metric
        - Pivot to get all metrics per profile
        - Fill NULL with 0
        """
        query = f"""
        SELECT
            gpu_i_profile,
            AVG(CASE WHEN metric_id = 'GPU_UTILIZATION' THEN CAST(value_bits AS FLOAT) ELSE 0 END) AS GPU_UTILIZATION,
            AVG(CASE WHEN metric_id = 'POWER_USAGE' THEN CAST(value_bits AS FLOAT) ELSE 0 END) AS POWER_USAGE,
            AVG(CASE WHEN metric_id = 'TEMPERATURE' THEN CAST(value_bits AS FLOAT) ELSE 0 END) AS TEMPERATURE,
            AVG(CASE WHEN metric_id = 'MEMORY_UTILIZATION' THEN CAST(value_bits AS FLOAT) ELSE 0 END) AS MEMORY_UTILIZATION
        FROM gpu_mig_telemetry_v1
        WHERE gpu_index = {int(selected_gpu)}
        GROUP BY gpu_i_profile
        """
        df = self.reader.query(query)
        # Set gpu_i_profile as index for radar chart compatibility
        if not df.empty and 'gpu_i_profile' in df.columns:
            df = df.set_index('gpu_i_profile')
        return df

    # 7. Tab8: Box plot raw data
    @measure_performance_streaming
    @auto_streaming_wrapper
    def compute_tab8_box(self, metric, gpu):
        """
        Equivalent to:
        - Filter by metric and GPU
        - Return all raw values (no aggregation)
        """
        query = f"""
        SELECT
            gpu_index,
            gpu_i_profile,
            gpu_i_id,
            CAST(value_bits AS FLOAT) AS value_numeric,
            metric_id,
            time,
            gpu_i_profile || '_id_' || gpu_i_id AS instance_key
        FROM gpu_mig_telemetry_v1
        WHERE metric_id = '{metric}'
          AND gpu_index = {int(gpu)}
        ORDER BY time ASC
        """
        return self.reader.query(query)