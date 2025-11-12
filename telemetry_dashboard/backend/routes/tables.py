from fastapi import APIRouter

router = APIRouter(prefix="/api/tables", tags=["tables"])

TABLE_LEVELS = {
    "gpu_telemetry": {"raw": "gpu_telemetry_v1", "agg": "gpu_telemetry_agg"},
    "gpu_cache_telemetry": {"raw": "gpu_cache_telemetry_v1", "agg": "gpu_cache_telemetry_agg"},
    "gpu_compute_efficiency": {"raw": "gpu_compute_efficiency_v1", "agg": "gpu_compute_efficiency_agg"},
    "gpu_edc_telemetry": {"raw": "gpu_edc_telemetry_v1", "agg": "gpu_edc_telemetry_agg"},
    "gpu_mig_telemetry": {"raw": "gpu_mig_telemetry_v1", "agg": "gpu_mig_telemetry_agg"},
}

CLASSES_MAP = {
    "gpu_telemetry": "TelemetryQueriesAggregation",
    "gpu_cache_telemetry": "CacheQueriesAggregation", 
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
