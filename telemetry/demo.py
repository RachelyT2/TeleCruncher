from telemetry.codec import TelemetryCodec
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
        "metric_id": 42,
        "value_type": "FLOAT32",
        "value_bits": int.from_bytes(struct.pack("<f", 73.5), "little"),
        "unit_code": 1,
        "scale_1eN": 0,
        "crc32c": 0,  # placeholder; encode יחשב את CRC בפועל
    }

    pkt = codec.encode_packet(fields)
    res = codec.decode_packet(pkt)
    print("OK:", res.ok, "ERR:", res.error)
    for k, v in res.data.items():
        print(f"{k}: {v}")
