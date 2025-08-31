import pytest
import struct
import time
from datetime import datetime
from telemetry_codec import TelemetryCodec  # נניח שהמחלקה שלך שמורה בקובץ telemetry_codec.py

# Fixtures
@pytest.fixture
def simple_schema(tmp_path):
    """create temporary schema file"""
    schema = {
        "field_str": {"type": "string", "length": 5},
        "field_int": {"type": "int", "bits": 16},
        "field_float": {"type": "float", "min": 0.0, "max": 10.0, "precision_bits": 16},
        "field_bool": {"type": "bool"},
        "field_enum": {"type": "enum", "values": ["A", "B", "C"]},
        "field_time": {"type": "time", "bits": 32}
    }
    file_path = tmp_path / "schema.json"
    with open(file_path, "w", encoding="utf-8") as f:
        import json
        json.dump(schema, f)
    return str(file_path)

@pytest.fixture
def codec(simple_schema):
    return TelemetryCodec(simple_schema)

# Tests
def test_pack_string(codec):
    b = codec._pack_string({"length": 5}, "abc", "field_str")
    assert b == b"abc\x00\x00"

def test_pack_int(codec):
    b = codec._pack_int({"bits": 16}, 500, "field_int")
    assert struct.unpack('<H', b)[0] == 500

def test_pack_float_scaled(codec):
    b = codec._pack_float({"min": 0.0, "max": 10.0, "precision_bits": 16}, 5.0, "field_float")
    val = struct.unpack('<H', b)[0]
    assert 0 <= val <= 65535

def test_pack_bool(codec):
    b = codec.packers["bool"]({}, True, "field_bool")
    assert b == b"\x01"
    b = codec.packers["bool"]({}, False, "field_bool")
    assert b == b"\x00"

def test_pack_enum(codec):
    b = codec._pack_enum({"values": ["A", "B", "C"]}, "B", "field_enum")
    # index של B הוא 1, מבוטא בתור 8-bit
    assert struct.unpack('B', b)[0] == 1

def test_pack_time_int(codec):
    ts = int(time.time())
    b = codec._pack_time({"bits": 32}, ts, "field_time")
    assert struct.unpack('<I', b)[0] == ts & 0xFFFFFFFF

def test_pack_time_datetime(codec):
    now = datetime.now()
    b = codec._pack_time({"bits": 32}, now, "field_time")
    val = struct.unpack('<I', b)[0]
    assert abs(val - int(now.timestamp())) < 2  # הבדל קטן בשל שניות

def test_encode_success(codec):
    data = {
        "field_str": "hi",
        "field_int": 123,
        "field_float": 7.5,
        "field_bool": True,
        "field_enum": "C",
        "field_time": int(time.time())
    }
    result = codec.encode(data)
    assert isinstance(result, bytes)
    # the length should be sum of all field sizes
    expected_length = 5 + 2 + 2 + 1 + 1 + 4
    assert len(result) == expected_length

def test_encode_missing_field(codec):
    data = {
        "field_str": "hi"
    }
    result = codec.encode(data)
    assert result is None

def test_invalid_enum_raises(codec):
    with pytest.raises(ValueError):
        codec._pack_enum({"values": ["X", "Y"]}, "Z", "field_enum")
