import json, os
from functools import lru_cache
from typing import Dict, Any, Tuple, Optional

DEFAULT_NAME = "schema.json"

def parse_pos(pos: str) -> Tuple[int, int]:
    s, e = pos.split("-")
    return int(s), int(e)

def _default_path() -> str:
    here = os.path.dirname(__file__)
    return os.path.join(here, DEFAULT_NAME)

def _env_path() -> Optional[str]:
    return os.environ.get("TELEMETRY_SCHEMA_PATH") or None

def load_schema(path: Optional[str] = None) -> Dict[str, Any]:
    candidate = path or _env_path() or _default_path()
    with open(candidate, "r", encoding="utf-8") as f:
        return json.load(f)

@lru_cache(maxsize=2)
def get_schema(path: Optional[str] = None) -> Dict[str, Any]:
    # cache per path to avoid re-reading
    key = path or "<default>"
    # lru_cache wraps function call; to key by path we just pass it through
    return load_schema(path)
