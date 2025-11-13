# Configure environment for tests: ensure telemetry schema path is available
import os
from pathlib import Path

# Project root (this file is placed at repository root)
PROJECT_ROOT = Path(__file__).parent.resolve()
# Path to the canonical telemetry schema in the repository
SCHEMA_PATH = PROJECT_ROOT / "src" / "schemas" / "schema" / "telemetry.schema.json"
if SCHEMA_PATH.exists():
    os.environ.setdefault("TELEMETRY_SCHEMA_PATH", str(SCHEMA_PATH))

# Also provide DB object schema path for tests that may rely on relative locations
DB_OBJECT_PATH = PROJECT_ROOT / "src" / "schemas" / "db_object" / "db_object.schema.json"
if DB_OBJECT_PATH.exists():
    os.environ.setdefault("DB_OBJECT_SCHEMA_PATH", str(DB_OBJECT_PATH))
