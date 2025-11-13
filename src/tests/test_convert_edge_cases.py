import pytest
from src.telemetry import convert

import os

HERE = os.path.dirname(__file__)  # the location of the test file
TELEMETRY_SCHEMA = os.environ.get(
    "TELEMETRY_SCHEMA_PATH",
    os.path.normpath(os.path.join(HERE, "../schemas/schema/telemetry.schema.json")),
)
DB_OBJECT_SCHEMA = os.environ.get(
    "DB_OBJECT_SCHEMA_PATH",
    os.path.normpath(os.path.join(HERE, "../schemas/db_object/db_object.schema.json")),
)


def test_large_values():
    """check handling of large numeric values"""
    data = {
        "device_id_ascii": "GPUDEV01",
        "gpu_index": 15,
        "timestamp_ns": 2**63 - 1,
        "scope": "THREAD",
        "block_id": 30,
        "thread_id": 1024,
        "metric_id": 65535,
        "value_bits": 1.7e308,
        "unit_code": 255,
        "scale_1eN": 9,
    }
    converted, _ = convert(
        source_schema_path=TELEMETRY_SCHEMA,
        target_schema_path=DB_OBJECT_SCHEMA,
        data=data,
    )
    # use .get() to avoid KeyError if conversion returns {} on error
    assert converted.get("timestamp_ns") == data["timestamp_ns"]
    assert converted.get("value_bits") == data["value_bits"]


def test_minimal_values():
    """check handling of minimal values"""
    data = {
        "device_id_ascii": "",
        "gpu_index": 0,
        "timestamp_ns": 0,
        "scope": "DEVICE",
        "block_id": 0,
        "thread_id": 0,
        "metric_id": 0,
        "value_bits": 0.0,
        "unit_code": 0,
        "scale_1eN": -9,
    }
    converted, _ = convert(
        source_schema_path=TELEMETRY_SCHEMA,
        target_schema_path=DB_OBJECT_SCHEMA,
        data=data,
    )
    assert converted.get("value_bits") == 0.0