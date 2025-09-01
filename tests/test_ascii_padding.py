import pytest
from telemetry import encode_packet

def test_ascii_id_with_padding_raises():
    fields = {
        "schema_version": 1,
        "device_id_ascii": "GPU123",  # קצר מדי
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

    # מצפים ל-ValueError עקב אורך לא חוקי
    with pytest.raises(ValueError, match=r"bytes field '.*' length mismatch: expected 8 bytes, got 6"):
        encode_packet(fields)
