from telemetry import encode_packet, decode_packet
from telemetry.schema import get_schema, parse_pos
from telemetry.bitops import set_bits_le
from telemetry.crc32c import crc32c

def test_enum_unknown_is_safe():
    fields = {
        "schema_version": 1,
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

    pkt = bytearray(encode_packet(fields))

    schema = get_schema(None)
    vt = schema["value_type"]
    s, e = parse_pos(vt["pos"])
    set_bits_le(pkt, s, e, 7)

    val = schema.get("validation", {}).get("crc32c")
    s_rng, e_rng = parse_pos(val["range_bits"])
    crc_input = bytes(pkt[: (e_rng // 8) + 1])
    comp = crc32c(crc_input)

    fs = schema[val["field"]]             
    s_crc, e_crc = parse_pos(fs["pos"])
    set_bits_le(pkt, s_crc, e_crc, comp)

    res = decode_packet(bytes(pkt))
    assert res.ok, res.error
    assert str(res.data["value_type"]).startswith("UNKNOWN(")
