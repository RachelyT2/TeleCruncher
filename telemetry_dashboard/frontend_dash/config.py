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

<<<<<<< HEAD
GRAPH_COLUMNS = {
    "gpu_cache_telemetry": ["l1_hits", "l1_misses", "l2_hits", "l2_misses"],
    "telemetry": [],
    "gpu_compute_efficiency": [],
    "gpu_edc_telemetry": [],
    "gpu_mig_telemetry": [],
}

=======
>>>>>>> d12479d6a5ee7deab3deb0d69e7deb20ab0f711b
