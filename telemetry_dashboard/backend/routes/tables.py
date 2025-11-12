from fastapi import APIRouter

router = APIRouter(prefix="/api/tables", tags=["tables"])

TABLE_LEVELS = {
    "telemetry": {"raw": ["gpu_telemetry_flat_v1"], "agg": ["telemetry_agg"]},
    "gpu_cache_telemetry": {"raw": ["gpu_cache_telemetry_v1"], "agg": ["gpu_cache_telemetry_agg"]},
    "gpu_compute_efficiency": {"raw": ["gpu_compute_efficiency_v1"], "agg": ["gpu_compute_efficiency_agg"]},
    "gpu_edc_telemetry": {"raw": ["gpu_edc_telemetry_v1"], "agg": ["gpu_edc_telemetry_agg"]},
    "gpu_mig_telemetry": {"raw": ["gpu_mig_telemetry_v1"], "agg": ["gpu_mig_telemetry_agg"]},
    "cache_efficiency": {"raw": ["gpu_cache_telemetry_v1", "gpu_compute_efficiency_v1"], "agg": ["gpu_cache_telemetry_agg", "gpu_compute_efficiency_agg"]},
}

CLASSES_MAP = {
    "telemetry": "TelemetryAggregation",
    "gpu_cache_telemetry": "CacheQueriesAggregation",
    "gpu_compute_efficiency": "ComputeEfficiencyAggregation",
    "gpu_edc_telemetry": "EdcTelemetryAggregation",
    "gpu_mig_telemetry": "MigQueriesAggregation",
    "cache_efficiency": "CacheEfficiencyQueries",

}

# def get_tables

@router.get("/")
def get_available_tables():
    return list(TABLE_LEVELS.keys())

