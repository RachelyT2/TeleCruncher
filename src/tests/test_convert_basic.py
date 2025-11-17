import pytest
from src.telemetry import convert

import os

HERE = os.path.dirname(__file__)  # the location of the test file
# point to actual repo schema locations (tests live in src/tests)
TELEMETRY_SCHEMA = os.path.normpath(os.path.join(HERE, "../schemas/schema/telemetry.schema.json"))
DB_OBJECT_SCHEMA = os.path.normpath(os.path.join(HERE, "../schemas/db_object/db_object.schema.json"))

SAMPLE_DATA = {
    "device_id_ascii": "GPUDEV01",
    "gpu_index": 0,
    "timestamp_ns": 1725086400000000000,
    "scope": "THREAD",
    "block_id": 17,
    "thread_id": 5,
    "metric_id": 42,
    "value_bits": 73.5,
    "unit_code": 1,
    "scale_1eN": 0
}

def test_convert_full_fields():
    """check conversion with all fields present"""
    converted, _ = convert(source_schema_path=TELEMETRY_SCHEMA, target_schema_path=DB_OBJECT_SCHEMA, data=SAMPLE_DATA)
    assert isinstance(converted, dict)
    assert len(converted) > 0
    for key in converted:
        assert key in SAMPLE_DATA

def test_convert_empty_data():
    """check conversion with empty data"""
    converted, _ = convert(source_schema_path=TELEMETRY_SCHEMA, target_schema_path=DB_OBJECT_SCHEMA, data={})
    assert converted == {}

def test_convert_extra_fields():
    """check that fields not present in both schemas are discarded"""
    data = SAMPLE_DATA.copy()
    data["extra_field"] = 999
    converted, _ = convert(source_schema_path=TELEMETRY_SCHEMA, target_schema_path=DB_OBJECT_SCHEMA, data=data)
    assert "extra_field" not in converted