from fastapi import APIRouter, HTTPException
from datetime import datetime
from telemetry_dashboard.backend.models.query_params import TelemetryQuery
from telemetry_dashboard.backend.routes.tables import TABLE_LEVELS, CLASSES_MAP
from telemetry_dashboard.backend.dispatcher import get_dispatcher
from telemetry_dashboard.backend.config import AGG_THRESHOLD_SECONDS, OPTIONS_METHODS_MAP
import pandas as pd
import numpy as np
from typing import Any

router = APIRouter(prefix="/api/telemetry", tags=["telemetry"])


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


def choose_table_by_time(table_name: str, start_time: str, end_time: str) -> list[str]:

    levels = TABLE_LEVELS.get(table_name)
    if not levels:
        raise ValueError(f"Unknown table: {table_name}")

    raw_table = levels["raw"]
    agg_table = levels.get("agg", raw_table)

    fmt = "%Y-%m-%dT%H:%M:%SZ"
    try:
        start_dt = datetime.strptime(start_time, fmt)
        end_dt = datetime.strptime(end_time, fmt)
    except ValueError:
        fmt = "%Y-%m-%d %H:%M:%S"
        start_dt = datetime.strptime(start_time, fmt)
        end_dt = datetime.strptime(end_time, fmt)

    delta_seconds = (end_dt - start_dt).total_seconds()
    
    chosen_table = agg_table if delta_seconds > AGG_THRESHOLD_SECONDS else raw_table
    return chosen_table


def unwrap_streaming_result(result):
    """
    Unwrap result from streaming decorators.
    The decorators return tuple (stats_dict, dataframe) - we want the dataframe.
    """
    if isinstance(result, tuple):
        if len(result) == 2:
            stats, data = result
            
            if isinstance(data, pd.DataFrame):
                return data
            
            if hasattr(data, '__iter__') and not isinstance(data, (str, bytes, pd.DataFrame)):
                last_result = None
                for item in data:
                    if isinstance(item, tuple) and len(item) == 2:
                        _, partial_df = item
                        last_result = partial_df
                    else:
                        last_result = item
                
                if isinstance(last_result, pd.DataFrame):
                    return last_result
        
        return result[-1]
    
    return result


@router.get("/options/{table_name}")
def get_table_options(table_name: str):
    """
    Get available filter options for a specific table.
    """
    if table_name not in TABLE_LEVELS:
        raise HTTPException(status_code=400, detail=f"Invalid table name: {table_name}")
    
    class_name = CLASSES_MAP.get(table_name)
    if not class_name:
        raise HTTPException(status_code=400, detail=f"No class mapped for table: {table_name}")
    
    if table_name not in OPTIONS_METHODS_MAP:
        return {} 

    try:
        from telemetry_dashboard.backend.dispatcher import GRAPH_DISPATCHER
        
        if class_name not in GRAPH_DISPATCHER:
            raise HTTPException(
                status_code=400, 
                detail=f"No aggregation instance found for class: {class_name}"
            )

        agg_instance = None
        for method in GRAPH_DISPATCHER[class_name].values():
            agg_instance = method.__self__
            break
        
        if not agg_instance:
            raise HTTPException(
                status_code=500,
                detail=f"Could not retrieve instance for {class_name}"
            )

        result = {}
        methods_config = OPTIONS_METHODS_MAP[table_name]
        
        for key, method_name in methods_config.items():
            if hasattr(agg_instance, method_name):
                method = getattr(agg_instance, method_name)
                result[key] = method()
            else:
                result[key] = []
        
        return result
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to fetch options: {str(e)}")

@router.post("/")
def get_telemetry(query: TelemetryQuery):
   
    if not query.table_name or query.table_name not in TABLE_LEVELS:
        raise HTTPException(status_code=400, detail=f"Invalid table name: {query.table_name}")
    
    if not query.func_name:
        raise HTTPException(status_code=400, detail="func_name is required")

    chosen_table = choose_table_by_time(query.table_name, query.start_time, query.end_time)
    
    class_name = CLASSES_MAP.get(query.table_name)
    if not class_name:
        raise HTTPException(status_code=400, detail=f"No class mapped for table: {query.table_name}")
    
    try:

        dispatcher_func = get_dispatcher(class_name, query.func_name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    try:
        result = dispatcher_func(
            chosen_table,
            query.start_time,
            query.end_time,
            query.selected
        )
        
        df = unwrap_streaming_result(result)
        df = to_pandas_safe(df)
        
        if df is None or df.empty:
            return {"data": [], "table_used": chosen_table, "message": "No data found"}
        
        data = safe_to_json(df)
        
        return {"data": data, "table_used": chosen_table}
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Aggregation failed: {str(e)}")