"""
Data Loader Utility
Communicates with backend API to fetch telemetry data
"""

import requests
import pandas as pd

API_BASE = "http://127.0.0.1:8000/api"


def get_available_tables():
    """Return list of table metadata from backend /api/tables"""
    try:
        r = requests.get(f"{API_BASE}/tables", timeout=10)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"[GET_TABLES] ❌ Failed to fetch tables: {e}")
        return []


def get_available_options(table_name: str):
    """
    Get available filter options for a table (metrics, gpus, profiles, etc.)
    
    Args:
        table_name: Base table name (e.g., "gpu_mig_telemetry")
    
    Returns:
        dict: {"metrics": [...], "gpus": [...], "profiles": [...]}
    """
    try:
        r = requests.get(f"{API_BASE}/telemetry/options/{table_name}", timeout=10)
        r.raise_for_status()
        data = r.json()
        
        print(f"[GET_OPTIONS] ✅ Fetched options for {table_name}:")
        print(f"  - Metrics: {len(data.get('metrics', []))}")
        print(f"  - GPUs: {len(data.get('gpus', []))}")
        print(f"  - Profiles: {len(data.get('profiles', []))}")
        
        return data
        
    except requests.exceptions.HTTPError as e:
        print(f"[GET_OPTIONS] ❌ HTTP error for {table_name}: {e}")
        return {"metrics": [], "gpus": [], "profiles": []}
    except requests.exceptions.Timeout:
        print(f"[GET_OPTIONS] ⏱️ Request timeout for {table_name}")
        return {"metrics": [], "gpus": [], "profiles": []}
    except Exception as e:
        print(f"[GET_OPTIONS] ⚠️ Failed to fetch options for {table_name}: {e}")
        return {"metrics": [], "gpus": [], "profiles": []}


def load_data(func_name: str, table_name: str, selected: dict, start_iso: str, end_iso: str):
    """
    Call backend /api/telemetry with function name and parameters.
    Returns (df, used_table).
    
    Args:
        func_name: Name of aggregation function to call
        table_name: Base table name (e.g., "gpu_mig_telemetry")
        selected: Dict of filter parameters (varies by function)
        start_iso: ISO timestamp string
        end_iso: ISO timestamp string
    
    Returns:
        tuple: (pandas.DataFrame, actual_table_used)
    """
    
    payload = {
        "func_name": func_name,
        "table_name": table_name,
        "selected": selected,
        "start_time": start_iso,
        "end_time": end_iso,
    }
    
    try:
        r = requests.post(f"{API_BASE}/telemetry", json=payload, timeout=60)
        r.raise_for_status()
        res = r.json()
    except requests.exceptions.Timeout:
        print(f"[LOAD_DATA] ⏱️ Request timeout for {func_name}")
        return pd.DataFrame(), table_name
    except requests.exceptions.RequestException as e:
        print(f"[LOAD_DATA] ❌ Request failed: {e}")
        return pd.DataFrame(), table_name
    except Exception as e:
        print(f"[LOAD_DATA] ❌ Unexpected error: {e}")
        return pd.DataFrame(), table_name
    
    # Handle empty or missing data
    if not res.get("data"):
        print(f"[LOAD_DATA] ⚠️ No data returned for {func_name} on {table_name}")
        return pd.DataFrame(), res.get("table_used", table_name)
    
    # Convert to DataFrame
    df = pd.DataFrame(res["data"])
    used_table = res.get("table_used", table_name)
    
    # Unwrap single-element lists (common in InfluxDB results)
    for col in df.columns:
        try:
            if df[col].apply(lambda x: isinstance(x, list) and len(x) == 1).all():
                df[col] = df[col].apply(lambda x: x[0])
        except Exception:
            pass
    
    # Parse time columns if they exist
    time_cols = [c for c in df.columns if 'time' in c.lower()]
    for col in time_cols:
        try:
            df[col] = pd.to_datetime(df[col])
        except Exception:
            pass
    
    print(f"[LOAD_DATA] ✅ Loaded {len(df)} rows from {used_table} via {func_name}")
    return df, used_table