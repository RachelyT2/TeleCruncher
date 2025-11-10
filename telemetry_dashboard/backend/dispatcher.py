
from telemetry_dashboard.backend.aggregations.mig_queries_aggregation import MigQueriesAggregation

# Create singleton instances
_mig_aggregations = MigQueriesAggregation()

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
    }
    # Add more classes here as needed
    # "CacheTelemetryAggregation": {...},
    # "ComputeEfficiencyAggregation": {...},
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
        raise ValueError(f"Unknown class name: {class_name}")
    
    if func_name not in GRAPH_DISPATCHER[class_name]:
        raise ValueError(f"Unknown function name '{func_name}' for class '{class_name}'")
    
    return GRAPH_DISPATCHER[class_name][func_name]

