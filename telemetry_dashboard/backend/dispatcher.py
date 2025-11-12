from telemetry_dashboard.backend.aggregations.mig_queries_aggregation import MigQueriesAggregation
from telemetry_dashboard.backend.aggregations.cache_queries_aggregation import CacheQueriesAggregation
from telemetry_dashboard.backend.aggregations.telemetry_queries_aggregation import TelemetryQueriesAggregation
from telemetry_dashboard.backend.aggregations.cache_efficiency_queries import CacheEfficiencyQueries
from telemetry_dashboard.backend.aggregations.mig_cache_efficiency_queries import MigCacheEfficiencyQueries

# Create singleton instances
_mig_aggregations = MigQueriesAggregation()
_cache_aggregations = CacheQueriesAggregation()
_telemetry_aggregations = TelemetryQueriesAggregation()
_cache_efficiency = CacheEfficiencyQueries()
_mig_cache_efficiency = MigCacheEfficiencyQueries()

# Map of class names to instance methods
GRAPH_DISPATCHER = {
    "MigQueriesAggregation": {
        "compute_tab1_agg": _mig_aggregations.compute_tab1_agg,
        "compute_tab2_efficiency": _mig_aggregations.compute_tab2_efficiency,
        "compute_tab3_wide": _mig_aggregations.compute_tab3_wide,
        "compute_tab4_wide": _mig_aggregations.compute_tab4_wide,
        "compute_tab5_heatmap": _mig_aggregations.compute_tab5_heatmap,
        "compute_tab6_radar": _mig_aggregations.compute_tab6_radar,
        "compute_tab7_box": _mig_aggregations.compute_tab7_box
    },
    "CacheQueriesAggregation": {
        "compute_tab1_timeseries": _cache_aggregations.compute_tab1_timeseries,
        "compute_tab2_hit_rates": _cache_aggregations.compute_tab2_hit_rates,
        "compute_tab3_bytes": _cache_aggregations.compute_tab3_bytes,
        "compute_tab4_heatmap": _cache_aggregations.compute_tab4_heatmap,
        "compute_tab5_evictions": _cache_aggregations.compute_tab5_evictions,
        "compute_tab6_radar": _cache_aggregations.compute_tab6_radar,
        "compute_tab7_distribution": _cache_aggregations.compute_tab7_distribution
    },
    "TelemetryQueriesAggregation": {
        "compute_tab1_timeseries": _telemetry_aggregations.compute_tab1_timeseries,
        "compute_tab2_top": _telemetry_aggregations.compute_tab2_top,
        "compute_tab3_heatmap": _telemetry_aggregations.compute_tab3_heatmap,
        "compute_tab4_distribution": _telemetry_aggregations.compute_tab4_distribution,
        "compute_tab5_radar": _telemetry_aggregations.compute_tab5_radar
    },
    "CacheEfficiencyQueries": {
        "compute_cache_timebucketed": _cache_efficiency.compute_cache_timebucketed,
        "compute_cache_scatter": _cache_efficiency.compute_cache_scatter,
        "compute_anomalies": _cache_efficiency.compute_anomalies,
    },
    "MigCacheEfficiencyQueries": {
        "compute_mig_cache_efficiency": _mig_cache_efficiency.compute_mig_cache_efficiency,
        "compute_hit_ratio_vs_utilization": _mig_cache_efficiency.compute_hit_ratio_vs_utilization,
        "compute_profile_comparison_stats": _mig_cache_efficiency.compute_profile_comparison_stats,
        "compute_l1_vs_l2_dependency": _mig_cache_efficiency.compute_l1_vs_l2_dependency,
        "compute_correlation_matrix_data": _mig_cache_efficiency.compute_correlation_matrix_data,
        "compute_temporal_stability": _mig_cache_efficiency.compute_temporal_stability,
        "compute_efficiency_index": _mig_cache_efficiency.compute_efficiency_index,
        "compute_misses_per_memory_utilization": _mig_cache_efficiency.compute_misses_per_memory_utilization
    }
}


def get_dispatcher(class_name: str, func_name: str):
    """
    Return the correct bound method for the given class and function name.
    
    Args:
        class_name: Name of the aggregation class
        func_name: Name of the method to call
    
    Returns:
        Bound method that can be called directly
    
    Raises:
        ValueError: If class or function name is not found
    """
    if class_name not in GRAPH_DISPATCHER:
        available_classes = list(GRAPH_DISPATCHER.keys())
        raise ValueError(
            f"Unknown class name: '{class_name}'. "
            f"Available classes: {available_classes}"
        )
    
    if func_name not in GRAPH_DISPATCHER[class_name]:
        available_funcs = list(GRAPH_DISPATCHER[class_name].keys())
        raise ValueError(
            f"Unknown function name '{func_name}' for class '{class_name}'. "
            f"Available functions: {available_funcs}"
        )
    
    return GRAPH_DISPATCHER[class_name][func_name]