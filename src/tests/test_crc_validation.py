from src.telemetry import encode_packet, decode_packet

def test_crc_mismatch_detected():
    base = {
        "schema_version": 1,
        "device_id_ascii": "GPUDEV01",
        "gpu_index": 0,
        "seq_no": 1,
        "timestamp_ns": 1725086400000000000,
        "scope": "THREAD",
        "block_id": 0xFFFF,
        "thread_id": 0xFFFF,
        "metric_id": 0,
        "value_type": "UINT64",
        "value_bits": 123,
        "unit_code": 0,
        "scale_1eN": 0,
        "crc32c": 0,
    }
    pkt = bytearray(encode_packet(base))

    pkt[10] ^= 0xFF  
    res = decode_packet(bytes(pkt))
    assert not res.ok
    assert "CRC32C mismatch" in (res.error or "")
