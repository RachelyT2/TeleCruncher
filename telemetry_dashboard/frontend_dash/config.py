KNOWN_TAGS = {
    'gpu_cache_telemetry_v1': ['device_id_ascii', 'gpu_index', 'scope'],
    'gpu_telemetry_flat_v1':  ["device_id_ascii","gpu_index", "scope","block_id","thread_id","metric_id",],
    'gpu_mig_telemetry_v1': ["device_id_ascii", "gpu_index","gpu_i_profile", "gpu_i_id", "metric_id"],
    'gpu_compute_efficiency_v1': ["device_id","gpu_index","metric_id","scope"],
    'gpu_edc_telemetry_v1':["schema_id","device_id_ascii","gpu_index","error_category","error_severity","recovery_action"],
    'gpu_cache_telemetry': ['device_id_ascii', 'gpu_index', 'scope'],
    'telemetry':  ["device_id_ascii","gpu_index", "scope","block_id","thread_id","metric_id",],
    'gpu_mig_telemetry': ["device_id_ascii", "gpu_index","gpu_i_profile", "gpu_i_id", "metric_id"],
    'gpu_compute_efficiency': ["device_id","gpu_index","metric_id","scope"],
    'gpu_edc_telemetry':["schema_id","device_id_ascii","gpu_index","error_category","error_severity","recovery_action"],
}

GRAPH_COLUMNS = {
    "gpu_cache_telemetry": ["l1_hits", "l1_misses", "l2_hits", "l2_misses"],
    "telemetry": [],
    "gpu_compute_efficiency": [],
    "gpu_edc_telemetry": [],
    "gpu_mig_telemetry": [],
}


# --- Column mapping for each table type ---
COLUMN_MAP = {
    "gpu_cache_telemetry_v1": {
        "composite_tag":"composite_tag",
        "device_id_ascii":"device_id_ascii",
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
        "composite_tag":"composite_tag",
        "device_id_ascii":"device_id_ascii",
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
    }
}

def get_columns(table_name: str):
    """Return the correct column mapping dict for the given table."""
    if table_name not in COLUMN_MAP:
        raise ValueError(f"Unknown table name: {table_name}")
    return COLUMN_MAP[table_name]
