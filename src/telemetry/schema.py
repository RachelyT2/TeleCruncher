import json, os
from functools import lru_cache
from typing import Dict, Any, Tuple, Optional

DEFAULT_NAME = "../schemas/telemetry.schema.json"

def parse_pos(pos: str) -> Tuple[int, int]:
    """Parse 'start-end' string into integer tuple."""
    s, e = pos.split("-")
    return int(s), int(e)

def _default_path() -> str:
    """Return default schema path."""
    here = os.path.dirname(__file__)
    return os.path.join(here, DEFAULT_NAME)

def _env_path() -> Optional[str]:
    """Return schema path from environment variable."""
    return os.environ.get("TELEMETRY_SCHEMA_PATH") or None

META_KEYS = {"schema_name", "total_bits", "validation", "endianness"}

def _validate_schema(schema: Dict[str, Any]) -> None:
    """Basic check of schema structure and required keys."""
    if not isinstance(schema, dict):
        raise ValueError("Schema must be a dictionary")
    for k, v in schema.items():
        if k in META_KEYS:
            continue
        if not isinstance(v, dict) or "type" not in v or "bits" not in v or "pos" not in v:
            raise ValueError(f"Field '{k}' missing required keys (type, bits, pos)")

def load_schema(path: Optional[str] = None) -> Dict[str, Any]:
    """Load and validate schema JSON from file."""
    candidate = path or _env_path() or _default_path()
    with open(candidate, "r", encoding="utf-8") as f:
        schema = json.load(f)
    _validate_schema(schema)
    return schema

@lru_cache(maxsize=2)
def get_schema(path: Optional[str] = None) -> Dict[str, Any]:
    """Return cached schema dictionary."""
    return load_schema(path)


def get_record_size_from_schema(schema_file):
    with open(schema_file, 'r') as f:
        schema = json.load(f)
    total_bits = schema["total_bits"]
    return (total_bits + 7) // 8 