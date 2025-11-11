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
    "telemetry": ["TelemetryAggregation"],
    "gpu_cache_telemetry": ["CacheQueriesAggregation"],
    "gpu_compute_efficiency": ["ComputeEfficiencyAggregation"],
    "gpu_edc_telemetry": ["EdcTelemetryAggregation"],
    "gpu_mig_telemetry": ["MigQueriesAggregation"],
    "cache_efficiency": ["CacheEfficiencyQueries"],

}

# מיפוי של פונקציות שדורשות JOIN עם טבלאות משניות
MULTI_TABLE_FUNCTIONS = {
    "CacheQueriesAggregation": {
        "compute_cache_timebucketed": ["gpu_cache_telemetry", "gpu_compute_efficiency"],
        "compute_cache_scatter": ["gpu_cache_telemetry", "gpu_compute_efficiency"],
        "compute_anomalies": ["gpu_cache_telemetry", "gpu_compute_efficiency"],
    },
    # ניתן להוסיף עוד classes וה-functions שלהם כאן
}


def get_required_tables(class_name: str, func_name: str) -> list:
    """
    מחזיר את רשימת הטבלאות הנדרשות לפונקציה מסוימת
    
    Args:
        class_name: שם הקלאס (למשל "CacheQueriesAggregation")
        func_name: שם הפונקציה (למשל "compute_cache_timebucketed")
    
    Returns:
        רשימת שמות טבלאות בסיסיים (ללא _v1 או _agg)
    """
    if class_name in MULTI_TABLE_FUNCTIONS:
        return MULTI_TABLE_FUNCTIONS[class_name].get(func_name, [])
    return []


@router.get("/")
def get_available_tables():
    return [
        {"name": name, "raw": val["raw"], "agg": val["agg"]}
        for name, val in TABLE_LEVELS.items()
    ]

