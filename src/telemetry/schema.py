import json, os
from functools import lru_cache
from typing import Dict, Any, List, Tuple, Optional

DEFAULT_NAME = "../schemas/telemetry.schema.json"
DEFAULT_NAME_OBJ = "../schemas/db_object.schema.json"  
META_KEYS = {"schema_name", "endianness", "total_bits", "validation"}


def parse_pos(pos: str) -> Tuple[int, int]:
    """Parse 'start-end' string into integer tuple."""
    s, e = pos.split("-")
    return int(s), int(e)

def _default_path() -> str:
    """Return default schema path."""
    here = os.path.dirname(__file__)
    return os.path.join(here, DEFAULT_NAME)

def _default_schema_object_path() -> str:
    """Return default schema object path."""
    here = os.path.dirname(__file__)
    return os.path.join(here, DEFAULT_NAME_OBJ)

def _env_path() -> Optional[str]:
    """Return schema path from environment variable."""
    return os.environ.get("TELEMETRY_SCHEMA_PATH") or None

META_KEYS = {"schema_name", "total_bits", "validation", "endianness"}

def _validate_schema(schema: Dict[str, Any], required_fields: List[str]) -> None:
    """Basic check of schema structure and required keys."""
    if not isinstance(schema, dict):
        raise ValueError("Schema must be a dictionary")
    for k, v in schema.items():
        if k in META_KEYS:
            continue
        if not isinstance(v, dict) or (k not in META_KEYS and not all(field in v for field in required_fields)):
            raise ValueError(f"Field '{k}' missing required sub-keys: {required_fields}")

def load_schema(path: Optional[str] = None, required_fields: List[str] = None) -> Dict[str, Any]:
    """Load and validate schema JSON from file."""
    candidate = path or _env_path() or _default_path()
    with open(candidate, "r", encoding="utf-8") as f:
        schema = json.load(f)
    _validate_schema(schema, required_fields or [])
    return schema

@lru_cache(maxsize=2)
def get_schema(path: Optional[str] = None, required_fields: Optional[List[str]] = None) -> Dict[str, Any]:
    """Return cached schema dictionary."""
    return load_schema(path, required_fields or [])

def get_record_size_from_schema(schema_file):
    with open(schema_file, 'r') as f:
        schema = json.load(f)
    total_bits = schema["total_bits"]

    return (total_bits + 7) // 8 

