from fastapi import APIRouter

router = APIRouter(prefix="/api/tables", tags=["tables"])

TABLE_LEVELS = {
    "telemetry": {"raw": "gpu_telemetry_flat_v1", "agg": "telemetry_agg"},
    "gpu_cache_telemetry": {"raw": "gpu_cache_telemetry_v1", "agg": "gpu_cache_telemetry_agg"},
    "gpu_compute_efficiency": {"raw": "gpu_compute_efficiency_v1", "agg": "gpu_compute_efficiency_agg"},
    "gpu_edc_telemetry": {"raw": "gpu_edc_telemetry_v1", "agg": "gpu_edc_telemetry_agg"},
    "gpu_mig_telemetry": {"raw": "gpu_mig_telemetry_v1", "agg": "gpu_mig_telemetry_agg"},
}

CLASSES_MAP = {
    "telemetry": "TelemetryAggregation",
<<<<<<< HEAD
    "gpu_cache_telemetry": "CacheTelemetryAggregation",
=======
    "gpu_cache_telemetry": "CacheQueriesAggregation", 
>>>>>>> d12479d6a5ee7deab3deb0d69e7deb20ab0f711b
    "gpu_compute_efficiency": "ComputeEfficiencyAggregation",
    "gpu_edc_telemetry": "EdcTelemetryAggregation",
    "gpu_mig_telemetry": "MigQueriesAggregation",
}

@router.get("/")
def get_available_tables():
    return [
        {"name": name, "raw": val["raw"], "agg": val["agg"]}
        for name, val in TABLE_LEVELS.items()
    ]
