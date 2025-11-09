from fastapi import APIRouter, HTTPException
from datetime import datetime
from backend.models.query_params import TelemetryQuery
from backend.routes.tables import TABLE_LEVELS
from backend.core.db_connector import InfluxDBConnector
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


def choose_table_by_points(table_name: str, start_time: str, end_time: str) -> str:
    """
    Decide between RAW and AGG table based on number of points.
    🔥 FIX: Ensures connector is ALWAYS closed properly.
    """
    levels = TABLE_LEVELS.get(table_name)
    if not levels:
        raise ValueError(f"Unknown table: {table_name}")

    raw_table = levels["raw"]
    agg_table = levels.get("agg", raw_table)

    count_val = 0
    count_query = f"""
        SELECT COUNT(*) AS count_val
        FROM "{raw_table}"
        WHERE time >= '{start_time}' AND time <= '{end_time}'
    """
    print("🧩 Executing count query:\n", count_query)

    connector = None
    try:
        connector = InfluxDBConnector()
        
        try:
            raw_count_res = connector.query(count_query)
            df_count = to_pandas_safe(raw_count_res)
            print(f"Raw count query returned columns: {list(df_count.columns)}")
            
            if "count_val" in df_count.columns:
                count_val = int(df_count["count_val"].sum())
            else:
                count_cols = [c for c in df_count.columns if "count" in c.lower()]
                if count_cols:
                    count_val = int(df_count[count_cols[0]].sum())
                else:
                    print("⚠️ No explicit count column found in COUNT result.")
                    count_val = 0
            print(f"✅ Found count value = {count_val}")
            
        except Exception as e_count:
            print(f"⚠️ COUNT query failed: {e_count}. Using fallback SELECT")
            fallback_q = f"""
                SELECT * FROM "{raw_table}"
                WHERE time >= '{start_time}' AND time <= '{end_time}'
                LIMIT 10000
            """
            res_fallback = connector.query(fallback_q)
            df_fallback = to_pandas_safe(res_fallback)
            count_val = len(df_fallback)
            print(f"✅ Manual count (SELECT *) = {count_val}")

    except Exception as e:
        print(f"❌ Error during count: {e}")
        count_val = 0
    finally:
        if connector:
            try:
                connector.close()
                print("🔒 Connector closed after count.")
            except Exception as e_close:
                print(f"⚠️ Error closing connector: {e_close}")

    THRESHOLD = 100
    chosen = raw_table if count_val <= THRESHOLD else agg_table
    print(f"📊 Final chosen table: {chosen}")
    return chosen


@router.post("/")
def get_telemetry(query: TelemetryQuery):
    """
    Fetch telemetry data from chosen table.
    Returns all columns, no filtering or renaming.
    """
    if not query.table_name or query.table_name not in TABLE_LEVELS:
        raise HTTPException(status_code=400, detail="Invalid table name")

    chosen_table = choose_table_by_points(query.table_name, query.start_time, query.end_time)
    print(f"📊 Fetching data from table: {chosen_table}")

    sql_query = f'''
        SELECT *
        FROM "{chosen_table}"
        WHERE time >= '{query.start_time}' AND time <= '{query.end_time}'
        ORDER BY time DESC
        LIMIT {query.limit}
    '''

    connector = None
    try:
        connector = InfluxDBConnector()
        raw_res = connector.query(sql_query)
        df = to_pandas_safe(raw_res)
        print(f"✅ Query returned DataFrame with {len(df)} rows, columns: {list(df.columns)}")
        
    except Exception as e:
        print(f"⚠️ Data query failed for {chosen_table}: {e}")
        
        if chosen_table != TABLE_LEVELS[query.table_name]["raw"]:
            try:
                raw_table = TABLE_LEVELS[query.table_name]["raw"]
                print(f"🔁 Retrying data fetch from RAW table: {raw_table}")
                
                connector2 = InfluxDBConnector()
                raw_res2 = connector2.query(f'''
                    SELECT *
                    FROM "{raw_table}"
                    WHERE time >= '{query.start_time}' AND time <= '{query.end_time}'
                    ORDER BY time DESC
                    LIMIT {query.limit}
                ''')
                df = to_pandas_safe(raw_res2)
                chosen_table = raw_table
                connector2.close()
                print(f"✅ Fallback RAW query succeeded with {len(df)} rows.")
                
            except Exception as e2:
                print(f"❌ Fallback RAW query also failed: {e2}")
                raise HTTPException(status_code=500, detail="Failed to query telemetry data")
        else:
            raise HTTPException(status_code=500, detail="Failed to query telemetry data")
            
    finally:
        if connector:
            try:
                connector.close()
                print("🔒 Data query connector closed.")
            except Exception:
                pass

    if df.empty:
        print("ℹ️ No data found for the given query.")
        return {"data": [], "table_used": chosen_table, "message": "No data found"}

    data = safe_to_json(df)
    print(f"📤 Returning {len(data)} rows from table: {chosen_table}")
    return {"data": data, "table_used": chosen_table}