import pytest
from src.telemetry import convert

import os

HERE = os.path.dirname(__file__)  # the location of the test file
TELEMETRY_SCHEMA = os.path.join(HERE, "../schemas/telemetry.schema.json")
DB_OBJECT_SCHEMA = os.path.join(HERE, "../schemas/db_object.schema.json")

def test_large_values():
    """check handling of large numeric values"""
    data = {
        "schema_version": 255,
        "device_id_ascii": "GPUDEV01",
        "gpu_index": 15,
        "timestamp_ns": 2**63 - 1,
        "scope": "THREAD",
        "block_id": 30,
        "thread_id": 1024,
        "metric_id": 65535,
        "value_bits": 1.7e308,
        "unit_code": 255,
        "scale_1eN": 9
    }
    converted, _ = convert(source_schema_path=TELEMETRY_SCHEMA, target_schema_path=DB_OBJECT_SCHEMA, data=data)
    assert converted["timestamp_ns"] == data["timestamp_ns"]
    assert converted["value_bits"] == data["value_bits"]

def test_minimal_values():
    """check handling of minimal values"""
    data = {
        "schema_version": 0,
        "device_id_ascii": "",
        "gpu_index": 0,
        "timestamp_ns": 0,
        "scope": "DEVICE",
        "block_id": 0,
        "thread_id": 0,
        "metric_id": 0,
        "value_bits": 0.0,
        "unit_code": 0,
        "scale_1eN": -9
    }
    converted, _ = convert(source_schema_path=TELEMETRY_SCHEMA, target_schema_path=DB_OBJECT_SCHEMA, data=data)
    assert converted["value_bits"] == 0.0

