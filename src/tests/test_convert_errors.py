import pytest
from src.telemetry import convert

import os

HERE = os.path.dirname(__file__)  # the location of the test file
TELEMETRY_SCHEMA = os.path.join(HERE, "../schemas/telemetry.schema.json")
DB_OBJECT_SCHEMA = os.path.join(HERE, "../schemas/db_object.schema.json")

SAMPLE_DATA = {
    "schema_version": 1,
    "device_id_ascii": "GPUDEV01",
    "gpu_index": 0,
}

def test_file_not_found():
    """check that missing files are handled"""
    converted, _ = convert(source_schema_path="../schemas/nonexistent.json", target_schema_path=DB_OBJECT_SCHEMA, data=SAMPLE_DATA)
    assert converted == {}

def test_invalid_json(tmp_path):
    """check that invalid JSON files are handled"""
    bad_file = tmp_path / "bad.json"
    bad_file.write_text("{invalid_json: }")
    converted, _ = convert(source_schema_path=str(bad_file), target_schema_path=DB_OBJECT_SCHEMA, data=SAMPLE_DATA)
    assert converted == {}
