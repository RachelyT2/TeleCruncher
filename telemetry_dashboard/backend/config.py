# # --- Column mapping for each table type ---
# COLUMN_MAP = {
#     "gpu_cache_telemetry_v1": {
#         "composite_tag": "composite_tag",
#         "device_id_ascii": "device_id_ascii",
#         "time": "time",
#         "scope": "scope",
#         "gpu_index": "gpu_index",
#         "l1_hits": "l1_hits",
#         "l1_misses": "l1_misses",
#         "l1_evictions": "l1_evictions",
#         "l1_bytes": "l1_bytes",
#         "l2_hits": "l2_hits",
#         "l2_misses": "l2_misses",
#         "l2_evictions": "l2_evictions",
#         "l2_bytes": "l2_bytes"
#     },
#     "gpu_cache_telemetry_agg": {
#         "composite_tag": "composite_tag",
#         "device_id_ascii": "device_id_ascii",
#         "time": "time",
#         "scope": "scope",
#         "gpu_index": "gpu_index",
#         "l1_hits": "l1_hits_mean",
#         "l1_misses": "l1_misses_mean",
#         "l1_evictions": "l1_evictions_mean",
#         "l1_bytes": "l1_bytes_mean",
#         "l2_hits": "l2_hits_mean",
#         "l2_misses": "l2_misses_mean",
#         "l2_evictions": "l2_evictions_mean",
#         "l2_bytes": "l2_bytes_mean"
#     },
#     "gpu_mig_telemetry_v1": {
#         "gpu_index": "gpu_index",
#         "time": "time",
#         "gpu_i_profile": "gpu_i_profile",
#         "gpu_i_id": "gpu_i_id",
#         "metric_id": "metric_id",
#         "value_bits": "value_bits"
#     },
#     "gpu_mig_telemetry_agg": {
#         "gpu_index": "gpu_index",
#         "time": "time",
#         "gpu_i_profile": "gpu_i_profile",
#         "gpu_i_id": "gpu_i_id",
#         "metric_id": "metric_id",
#         "value_bits": "value_bits_mean"
#     }
# }


# def get_columns(table_name: str, col_name: str) -> str:
#     """
#     Return the actual column name for a logical column in a specific table.
#     Handles differences between raw and aggregated tables.
    
#     Args:
#         table_name: Physical table name (e.g., "gpu_mig_telemetry_v1")
#         col_name: Logical column name (e.g., "value_bits")
    
#     Returns:
#         Actual column name in the table
    
#     Raises:
#         ValueError: If table or column is not found
#     """
#     if table_name not in COLUMN_MAP:
#         raise ValueError(f"Unknown table name: {table_name}")
    
#     if col_name not in COLUMN_MAP[table_name]:
#         raise ValueError(f"Unknown column '{col_name}' for table '{table_name}'")
    
#     return COLUMN_MAP[table_name][col_name]
# --- Column mapping for each table type ---
COLUMN_MAP = {
    "gpu_cache_telemetry_v1": {
        "composite_tag": "composite_tag",
        "device_id_ascii": "device_id_ascii",
        "time": "time",
        "scope": "scope",
        "gpu_index": "gpu_index",
        "l1_hits": "l1_hits",
        "l1_misses": "l1_misses",
        "l1_evictions": "l1_evictions",
        "l1_bytes": "l1_bytes",
        "l2_hits": "l2_hits",
        "l2_misses": "l2_misses",
        "l2_evictions": "l2_evictions",
        "l2_bytes": "l2_bytes"
    },
    "gpu_cache_telemetry_agg": {
        "composite_tag": "composite_tag",
        "device_id_ascii": "device_id_ascii",
        "time": "time",
        "scope": "scope",
        "gpu_index": "gpu_index",
        "l1_hits": "l1_hits_mean",
        "l1_misses": "l1_misses_mean",
        "l1_evictions": "l1_evictions_mean",
        "l1_bytes": "l1_bytes_mean",
        "l2_hits": "l2_hits_mean",
        "l2_misses": "l2_misses_mean",
        "l2_evictions": "l2_evictions_mean",
        "l2_bytes": "l2_bytes_mean"
    },
    "gpu_mig_telemetry_v1": {
        "gpu_index": "gpu_index",
        "time": "time",
        "gpu_i_profile": "gpu_i_profile",
        "gpu_i_id": "gpu_i_id",
        "metric_id": "metric_id",
        "value_bits": "value_bits"
    },
    "gpu_mig_telemetry_agg": {
        "gpu_index": "gpu_index",
        "time": "time",
        "gpu_i_profile": "gpu_i_profile",
        "gpu_i_id": "gpu_i_id",
        "metric_id": "metric_id",
        "value_bits": "value_bits_mean"
    },
    "gpu_compute_efficiency_v1": {
        "device_id_ascii": "device_id_ascii",
        "gpu_index": "gpu_index",
        "time": "time",
        "metric_id": "metric_id",
        "value_float": "value_float"
    },
    "gpu_compute_efficiency_agg": {
        "device_id_ascii": "device_id_ascii",
        "gpu_index": "gpu_index",
        "time": "time",
        "metric_id": "metric_id",
        "value_float": "value_float_mean"
    },
}


def get_columns(table_name: str, col_name: str) -> str:
    """
    Return the actual column name for a logical column in a specific table.
    Handles differences between raw and aggregated tables.
    
    Args:
        table_name: Physical table name (e.g., "gpu_mig_telemetry_v1")
        col_name: Logical column name (e.g., "value_bits")
    
    Returns:
        Actual column name in the table
    
    Raises:
        ValueError: If table or column is not found
    """
    if table_name not in COLUMN_MAP:
        raise ValueError(f"Unknown table name: {table_name}")
    
    if col_name not in COLUMN_MAP[table_name]:
        raise ValueError(f"Unknown column '{col_name}' for table '{table_name}'")
    
    return COLUMN_MAP[table_name][col_name]


OPTIONS_METHODS_MAP = {
    "gpu_mig_telemetry": {
        "metrics": "get_available_metrics",
        "gpus": "get_available_gpus",
        "profiles": "get_available_profiles"
    },
    "gpu_cache_telemetry": {
        "metrics": "get_available_metrics",
        "gpus": "get_available_gpus",
        "scopes": "get_available_scopes"
    },
    "cache_efficiency": {
        "gpus": "get_available_gpus"
    },
    # הוסף כאן טבלאות נוספות בצורה דומה
}

