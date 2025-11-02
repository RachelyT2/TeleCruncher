import json
import tempfile
import pathlib
import pytest
from TeleCruncher.src.telemetry.codec import TelemetryCodec

def test_schema_must_be_little_endian():
    bad = {
        "schema_name": "bad_endian",
        "endianness": "big",
        "total_bits": 8,
        "foo": {"type": "uint8", "bits": 8, "pos": "0-7"},
    }
    with tempfile.TemporaryDirectory() as td:
        p = pathlib.Path(td) / "schema.json"
        p.write_text(json.dumps(bad))
        with pytest.raises(ValueError):
            TelemetryCodec(str(p))

def test_total_bits_alloc():
    # minimal allocation of 16 bits
    good = {
        "schema_name": "tiny",
        "endianness": "little",
        "total_bits": 16,
        "a": {"type": "uint8", "bits": 8, "pos": "0-7"},
        "b": {"type": "uint8", "bits": 8, "pos": "8-15"},
    }
    with tempfile.TemporaryDirectory() as td:
        p = pathlib.Path(td) / "schema.json"
        p.write_text(json.dumps(good))
        codec = TelemetryCodec(str(p))
        pkt = codec.encode_packet({"a": 1, "b": 2})
        assert isinstance(pkt, (bytes, bytearray))
        res = codec.decode_packet(pkt)
        assert res.ok, res.error
