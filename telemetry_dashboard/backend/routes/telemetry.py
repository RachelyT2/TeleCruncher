"""
Telemetry API Route - Fixed Version
Routes requests to appropriate aggregation functions
"""

from fastapi import APIRouter, HTTPException
from datetime import datetime
from telemetry_dashboard.backend.models.query_params import TelemetryQuery
from telemetry_dashboard.backend.routes.tables import TABLE_LEVELS, CLASSES_MAP
from telemetry_dashboard.backend.core.db_connector import InfluxDBConnector
from telemetry_dashboard.backend.dispatcher import get_dispatcher
import pandas as pd
import numpy as np
from typing import Any

router = APIRouter(prefix="/api/telemetry", tags=["telemetry"], redirect_slashes=False)


def safe_to_json(df: pd.DataFrame):
    """
    Convert DataFrame to JSON-safe dict.
    Converts non-standard types to str and replaces NaN with None.
    """
    df_safe = df.copy()
    for col in df_safe.columns:
        if not pd.api.types.is_numeric_dtype(df_safe[col]) and not pd.api.types.is_string_dtype(df_safe[col]):
            df_safe[col] = df_safe[col].astype(str)
    df_safe = df_safe.replace({np.nan: None})
    return df_safe.to_dict(orient="records")


def to_pandas_safe(result: Any) -> pd.DataFrame:
    """
    Convert query result (DataFrame, dict, list, pyarrow.Table) to pandas DataFrame safely.
    """
    if result is None:
        return pd.DataFrame()
    if hasattr(result, "to_pandas"):
        try:
            df = result.to_pandas()
            if isinstance(df, pd.DataFrame):
                return df
        except Exception:
            pass
    if isinstance(result, pd.DataFrame):
        return result
    if isinstance(result, dict):
        return pd.DataFrame([result])
    try:
        return pd.DataFrame(result)
    except Exception:
        return pd.DataFrame()


def choose_table_by_time(table_name: str, start_time: str, end_time: str) -> str:
    """
    Choose between RAW and AGG table based on time range.
    If range > 5 minutes (300 seconds), use AGG table.
    Otherwise use RAW table.
    """
    levels = TABLE_LEVELS.get(table_name)
    if not levels:
        raise ValueError(f"Unknown table: {table_name}")

    raw_table = levels["raw"]
    agg_table = levels.get("agg", raw_table)

    # Parse datetime strings
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    try:
        start_dt = datetime.strptime(start_time, fmt)
        end_dt = datetime.strptime(end_time, fmt)
    except ValueError:
        # Fallback to alternative format
        fmt = "%Y-%m-%d %H:%M:%S"
        start_dt = datetime.strptime(start_time, fmt)
        end_dt = datetime.strptime(end_time, fmt)

    delta_seconds = (end_dt - start_dt).total_seconds()

    # Choose AGG if > 5 minutes, otherwise RAW
    chosen_table = agg_table if delta_seconds > 300 else raw_table
    print(f"📊 Time range: {delta_seconds}s → Using table: {chosen_table}")
    return chosen_table


def unwrap_streaming_result(result):
    """
    Unwrap result from streaming decorators.
    The decorators return tuple (stats_dict, dataframe) - we want the dataframe.
    """
    if isinstance(result, tuple):
        if len(result) == 2:
            # (stats, df) or (stats, generator)
            stats, data = result
            
            # If data is a DataFrame, return it
            if isinstance(data, pd.DataFrame):
                print(f"   📦 Unwrapped DataFrame: {len(data)} rows, {list(data.columns)}")
                return data
            
            # If data is a generator, consume it and return last result
            if hasattr(data, '__iter__') and not isinstance(data, (str, bytes, pd.DataFrame)):
                last_result = None
                for item in data:
                    if isinstance(item, tuple) and len(item) == 2:
                        # (progress, partial_df)
                        _, partial_df = item
                        last_result = partial_df
                    else:
                        last_result = item
                
                if isinstance(last_result, pd.DataFrame):
                    print(f"   📦 Unwrapped from generator: {len(last_result)} rows, {list(last_result.columns)}")
                    return last_result
        
        # If tuple but not what we expected, return last element
        return result[-1]
    
    # If not a tuple, return as-is
    return result


@router.get("/options/{table_name}")
def get_table_options(table_name: str):
    """
    Get available filter options for a specific table.
<<<<<<< HEAD
    Currently supports MIG table, can be extended for others.
=======
>>>>>>> d12479d6a5ee7deab3deb0d69e7deb20ab0f711b
    
    Args:
        table_name: Base table name (e.g., "gpu_mig_telemetry")
    
    Returns:
<<<<<<< HEAD
        dict: Available options for filtering (metrics, gpus, profiles, etc.)
=======
        dict: Available options for filtering (metrics, gpus, profiles, scopes, etc.)
>>>>>>> d12479d6a5ee7deab3deb0d69e7deb20ab0f711b
    """
    if table_name not in TABLE_LEVELS:
        raise HTTPException(status_code=400, detail=f"Invalid table name: {table_name}")
    
    class_name = CLASSES_MAP.get(table_name)
    if not class_name:
        raise HTTPException(status_code=400, detail=f"No class mapped for table: {table_name}")
    
    try:
<<<<<<< HEAD
        # For MIG table, we have specific methods
=======
        # For MIG table
>>>>>>> d12479d6a5ee7deab3deb0d69e7deb20ab0f711b
        if class_name == "MigQueriesAggregation":
            from telemetry_dashboard.backend.aggregations.mig_queries_aggregation import MigQueriesAggregation
            agg_instance = MigQueriesAggregation()
            
            metrics = agg_instance.get_available_metrics()
            gpus = agg_instance.get_available_gpus()
            profiles = agg_instance.get_available_profiles()
            
            return {
                "metrics": metrics,
                "gpus": gpus,
                "profiles": profiles
            }
        
<<<<<<< HEAD
        # For other tables, return empty options for now
        # TODO: Implement similar get_available_* methods for other table types
=======
        # For Cache table
        elif class_name == "CacheQueriesAggregation":
            from telemetry_dashboard.backend.aggregations.cache_queries_aggregation import CacheQueriesAggregation
            agg_instance = CacheQueriesAggregation()
            
            metrics = agg_instance.get_available_metrics()
            gpus = agg_instance.get_available_gpus()
            scopes = agg_instance.get_available_scopes()
            
            return {
                "metrics": metrics,
                "gpus": gpus,
                "scopes": scopes  # ← שימי לב - scopes ולא profiles!
            }
        
        # For other tables, return empty options for now
>>>>>>> d12479d6a5ee7deab3deb0d69e7deb20ab0f711b
        else:
            return {
                "metrics": [],
                "gpus": [],
<<<<<<< HEAD
                "profiles": []
=======
                "profiles": [],
                "scopes": []
>>>>>>> d12479d6a5ee7deab3deb0d69e7deb20ab0f711b
            }
            
    except Exception as e:
        print(f"❌ Error fetching options for {table_name}: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to fetch options: {str(e)}")


@router.post("/")
def get_telemetry(query: TelemetryQuery):
    """
    Fetch telemetry data using aggregation functions.
    Routes to appropriate function based on func_name.
    
    Expected payload:
    {
        "table_name": "gpu_mig_telemetry",
        "func_name": "compute_tab1_agg",
        "selected": {"metric": "GPU_UTILIZATION", "gpu_index": 0, ...},
        "start_time": "2024-01-01T00:00:00Z",
        "end_time": "2024-01-01T01:00:00Z"
    }
    """
    
    if not query.table_name or query.table_name not in TABLE_LEVELS:
        raise HTTPException(status_code=400, detail=f"Invalid table name: {query.table_name}")
    
    if not query.func_name:
        raise HTTPException(status_code=400, detail="func_name is required")
    
    # Choose appropriate table (raw vs agg)
    chosen_table = choose_table_by_time(query.table_name, query.start_time, query.end_time)
    
    # Get the aggregation class and function
    class_name = CLASSES_MAP.get(query.table_name)
    if not class_name:
        raise HTTPException(status_code=400, detail=f"No class mapped for table: {query.table_name}")
    
    try:
        # Get dispatcher function
        dispatcher_func = get_dispatcher(class_name, query.func_name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    try:
        # Call the aggregation function
        print(f"🔄 Calling {class_name}.{query.func_name} on {chosen_table}")
        print(f"   Parameters: {query.selected}")
        
        # The dispatcher already returns a bound method, so just call it directly
        result = dispatcher_func(
            chosen_table,
            query.start_time,
            query.end_time,
            query.selected
        )
        
        print(f"   🔍 Raw result type: {type(result)}")
        if isinstance(result, tuple):
            print(f"   🔍 Tuple length: {len(result)}")
            print(f"   🔍 First element type: {type(result[0])}")
            if len(result) > 1:
                print(f"   🔍 Second element type: {type(result[1])}")
        
        # Unwrap if needed (streaming decorators return tuples)
        df = unwrap_streaming_result(result)
        df = to_pandas_safe(df)
        
        if df is None or df.empty:
            print(f"⚠️ No data returned from {query.func_name}")
            return {"data": [], "table_used": chosen_table, "message": "No data found"}
        
        # Convert to JSON-safe format
        data = safe_to_json(df)
        
        print(f"✅ Returning {len(data)} rows from {chosen_table}")
        return {"data": data, "table_used": chosen_table}
        
    except Exception as e:
        print(f"❌ Error executing {query.func_name}: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Aggregation failed: {str(e)}")