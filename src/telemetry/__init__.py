from .codec import TelemetryCodec, DecodeResult
from .schema import get_schema, load_schema

_default_codec = TelemetryCodec()

def encode_packet(fields: dict, schema_path: str | None = None) -> bytes:
    codec = _default_codec if schema_path is None else TelemetryCodec(schema_path)
    return codec.encode_packet(fields)

def decode_packet(buf: bytes, schema_path: str | None = None) -> DecodeResult:
    codec = _default_codec if schema_path is None else TelemetryCodec(schema_path)
    return codec.decode_packet(buf)

def convert(source_schema_path: str | None = None, target_schema_path: str | None = None, data: dict | None = None) -> dict:
    return TelemetryCodec.convert(source_schema_path, target_schema_path, data)