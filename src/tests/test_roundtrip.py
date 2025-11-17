import struct
from src.telemetry import encode_packet, decode_packet

def test_roundtrip_float_and_ascii():
    fields = {
        "schema_id": 5,
        "device_id_ascii": "GPUDEV01",
        "gpu_index": 0,
        "seq_no": 12345,
        "timestamp_ns": 1725086400000000000,
        "scope": "THREAD",
        "block_id": 17,
        "thread_id": 5,
        "metric_id": 0,  # valid enum index
        "value_type": "FLOAT32",
        "value_bits": int.from_bytes(struct.pack("<f", 73.5), "little"),
        "unit_code": 1,
        "scale_1eN": 0,
        "crc32c": 0,
    }

    pkt = encode_packet(fields)
    res = decode_packet(pkt)
    assert res.ok, res.error
    d = res.data

    assert d["device_id_ascii"] == "GPUDEV01"
    assert d["gpu_index"] == 0
    assert d["seq_no"] == 12345
    assert d["scope"] == "THREAD"
    assert d["block_id"] == 17
    assert d["thread_id"] == 5
    assert d["metric_id"] == "TEMPERATURE"
    assert abs(float(d["value_bits"]) - 73.5) < 1e-6



