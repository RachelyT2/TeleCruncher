from TeleCruncher.src.telemetry.codec import TelemetryCodec
from telemetry.schema import get_schema
import struct

if __name__ == "__main__":
    codec = TelemetryCodec()  # load default schema.json

    fields = {
        "schema_version": 1,
        "device_id_ascii": "GPUDEV01",
        "gpu_index": 0,
        "seq_no": 12345,
        "timestamp_ns": 1725086400000000000,
        "scope": "THREAD",
        "block_id": 17,
        "thread_id": 5,
        "metric_id": "TEMPERATURE",
        "value_type": "FLOAT32",
        "value_bits": int.from_bytes(struct.pack("<f", 73.5), "little"),
        "unit_code": "%",
        "scale_1eN": 0,
        "crc32c": 0,  # placeholder; encode will calculate the actual CRC
    }

    # Encode/decode demo
    pkt = codec.encode_packet(fields)
    res = codec.decode_packet(pkt)
    print("OK:", res.ok, "ERR:", res.error)
    for k, v in res.data.items():
        print(f"{k}: {v}")

    # Convert demo
    try:
        converted = TelemetryCodec.convert(
            source_schema_path=None,
            target_schema_path=None,
            data=res.data
        )
        print(f"\nConverted from {len(res.data)} to {len(converted)} fields:")
        for k, v in converted.items():
            print(f"{k}: {v}")
    except FileNotFoundError:
        print("Schema files not found - skipping convert demo")
