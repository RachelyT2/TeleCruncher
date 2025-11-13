from src.telemetry import encode_packet, TelemetryCodec
from src.telemetry.schema import parse_pos
from src.telemetry.bitops import set_bits_le
from src.telemetry.crc32c import crc32c

def test_enum_unknown_raises():
    codec = TelemetryCodec()
    fields = {
        "schema_id": 5,
        "device_id_ascii": "GPUDEV01",
        "gpu_index": 0,
        "seq_no": 2,
        "timestamp_ns": 1725086400000000000,
        "scope": "THREAD",
        "block_id": 0,
        "thread_id": 0,
        "metric_id": 0,
        "value_type": "UINT64",
        "value_bits": 0,
        "unit_code": 0,
        "scale_1eN": 0,
        "crc32c": 0,
    }

    pkt = bytearray(codec.encode_packet(fields))

    # set invalid Enum value
    schema = codec.schema