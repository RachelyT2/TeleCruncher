from telemetry import decode_packet, encode_packet
from telemetry.schema import get_schema

if __name__ == "__main__":
    S = get_schema()  # load default schema.json
    # Minimal example: provide fields; encoder will write and then CRC.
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
        # encode float32 73.5 into lower 32b of value_bits via helper here (for demo, use same trick):
        "value_bits": 0,  # will be set below
        "unit_code": 1,
        "scale_1eN": 0
    }
    # put float32 73.5 into value_bits lower 32b
    import struct
    fields["value_bits"] = int.from_bytes(struct.pack("<f", 73.5), "little")

    pkt = encode_packet(fields)
    res = decode_packet(pkt)
    print("OK:", res.ok, "ERR:", res.error)
    for k, v in res.data.items():
        print(f"{k}: {v}")
