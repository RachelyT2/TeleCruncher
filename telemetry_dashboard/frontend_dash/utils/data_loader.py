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


def load_data(table_name: str, start_iso: str, end_iso: str, limit: int = 5000):
    """
    Call backend /telemetry and return (df, used_table).
    Normalizes time column to 'time' (pd.Timestamp).
    """
    
    payload = {
        "table_name": table_name,
        "start_time": start_iso,
        "end_time": end_iso,
        "limit": limit
    }
    
    try:
        r = requests.post(f"{API_BASE}/telemetry", json=payload, timeout=30)
        r.raise_for_status()
        res = r.json()
    except Exception as e:
        print(f"[LOAD_DATA] ❌ Request failed: {e}")
        return pd.DataFrame(), table_name
    
    if not res.get("data"):
        print(f"[LOAD_DATA] ⚠️ No data returned for {table_name}")
        return pd.DataFrame(), res.get("table_used", table_name)
    
    df = pd.DataFrame(res["data"])
    used_table = res.get("table_used", table_name)

    for col in df.columns:
        try:
            if df[col].apply(lambda x: isinstance(x, list) and len(x) == 1).all():
                df[col] = df[col].apply(lambda x: x[0])
        except Exception:
            pass
    return df, used_table