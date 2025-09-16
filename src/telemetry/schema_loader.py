from .schema import get_schema
import os
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__),".."))

SCHEMA_ROUTES = {
    1: {
        "source_schema_path": os.path.join(BASE_DIR, "schemas", "telemetry.schema.json"),
        "target_schema_path":os.path.join(BASE_DIR, "schemas", "db_object.schema.json")
    },
    2: {
        "source_schema_path": os.path.join(BASE_DIR,  "schemas", "gpu_cache_telemetry.schema.json"),
        "target_schema_path":os.path.join(BASE_DIR,  "schemas", "gpu_cache_telemetry.db_object.schema.json")
    }
}


SCHEMA_METADATA = {
    1: {
        "tags": ["device_id_ascii","gpu_index", "scope","block_id","thread_id","metric_id",],
        "fields": ["value_bits"],
    },
    2: {
        "tags": ["device_id_ascii", "gpu_index","scope"],
        "fields": ["l1_hits","l1_misses","l1_evictions","l1_bytes","l2_hits","l2_misses","l2_evictions","l2_bytes"]
    },
}
