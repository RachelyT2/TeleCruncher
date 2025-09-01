from telemetry import encode_packet, decode_packet

def test_ascii_id_with_padding():
    fields = {
        "schema_version": 1,
        "device_id_ascii": "GPU123",
        "gpu_index": 1,
        "seq_no": 3,
        "timestamp_ns": 1725086400000000000,
        "scope": "DEVICE",
        "block_id": 0xFFFF,
        "thread_id": 0xFFFF,
        "metric_id": 7,
        "value_type": "UINT64",
        "value_bits": 0,
        "unit_code": 0,
        "scale_1eN": 0,
        "crc32c": 0,
    }
    pkt = encode_packet(fields)
    res = decode_packet(pkt)
    assert res.ok, res.error
    assert res.data["device_id_ascii"] == "GPU123"
