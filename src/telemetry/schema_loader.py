from .schema import get_schema
import os
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__),".."))

SCHEMA_ROUTES = {
    5: {
        "source_schema_path": os.path.join(BASE_DIR, "schemas","schema" ,"telemetry.schema.json"),
        "target_schema_path":os.path.join(BASE_DIR, "schemas","db_object", "db_object.schema.json")
    },
    2: {
        "source_schema_path": os.path.join(BASE_DIR,  "schemas", "schema","gpu_cache_telemetry.schema.json"),
        "target_schema_path":os.path.join(BASE_DIR,  "schemas","db_object", "gpu_cache_telemetry.db_object.schema.json")
    },
    4:{
        "source_schema_path": os.path.join(BASE_DIR,  "schemas","schema", "gpu_compute_efficiency.schema.json"),
        "target_schema_path":os.path.join(BASE_DIR,  "schemas", "db_object","gpu_compute_telemetry.db_object.json")
    },
    1:{
        "source_schema_path": os.path.join(BASE_DIR,  "schemas","schema" ,"gpu_edc_telemetry.schema.json"),
        "target_schema_path":os.path.join(BASE_DIR,  "schemas","db_object" ,"gpu_edc_telemetry.db_object.json")
    },
    3:{
        "source_schema_path": os.path.join(BASE_DIR,  "schemas","schema", "gpu_mig_telemetry.schema.json"),
        "target_schema_path":os.path.join(BASE_DIR,  "schemas","db_object" ,"gpu_mig_telemetry.db_object.json")
    }
}


SCHEMA_METADATA = {
    5: {
        "tags": ["device_id_ascii","gpu_index", "scope","block_id","thread_id","metric_id",],
        "fields": ["value_bits"],
    },
    2: {
        "tags": ["device_id_ascii", "gpu_index","scope"],
        "fields": ["l1_hits","l1_misses","l1_evictions","l1_bytes","l2_hits","l2_misses","l2_evictions","l2_bytes"]
    },
    4:{
        "tags": ["device_id","gpu_index","metric_id","scope"],
        "fields": ["valvalue_float","unit_code"]
    },
    1: {
        "tags": ["schema_id","device_id_ascii","gpu_index","error_category","error_severity","recovery_action"],
        "fields": ["timestamp_ns","memory_location","error_count","affected_component","error_signature","reserved",]
    },
    3:{
        "tags": ["device_id_ascii", "gpu_index","gpu_i_profile", "gpu_i_id", "metric_id"],
        "fields": ["value_bits"]
    }
}
