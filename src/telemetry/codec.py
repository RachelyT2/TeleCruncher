from dataclasses import dataclass
from typing import Dict, Any, Optional, List, Tuple, Callable
import threading
import logging

from .schema import get_schema, parse_pos
from .crc32c import crc32c
from .types import read_generic, interpret_value_by_type, read_uint, write_generic
from .bitops import set_bits_le

# ----- LOGGING -----
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
ch = logging.StreamHandler()
ch.setLevel(logging.DEBUG)
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
ch.setFormatter(formatter)
logger.addHandler(ch)

# ----- CONSTANTS -----
META_KEYS = {"schema_name", "endianness", "total_bits", "validation"}
VALUE_BITS_KEY = "value_bits"
VALUE_TYPE_KEY = "value_type"

# ----- DYNAMIC INTERPRETERS -----
INTERPRETERS: Dict[str, Callable[[Any], Any]] = {
    "int": int,
    "float": float,
    "str": str,
    # add more interpreters as needed
}

@dataclass
class DecodeResult:
    ok: bool
    data: Dict[str, Any]
    error: Optional[str] = None

class TelemetryCodec:
    """Codec for encoding and decoding telemetry messages based on a schema."""

    def __init__(self, schema_path: Optional[str] = None):
        self.schema = get_schema(schema_path)

        if str(self.schema.get("endianness", "")).lower() != "little":
            raise ValueError("Only little-endian schemas are supported right now")


        self._lock = threading.Lock()
        with self._lock:
            self._sorted_fields: List[Tuple[str, Dict[str, Any]]] = self._iter_fields_sorted(self.schema)

    # ----- DYNAMIC INTERPRETER REGISTRATION -----
    @classmethod
    def register_interpreter(cls, type_name: str, func: Callable[[Any], Any]) -> None:
        """Register a custom interpreter for a dynamic type."""
        INTERPRETERS[type_name] = func

    # ----- INTERNAL METHODS -----
    @staticmethod
    def _iter_fields_sorted(schema: Dict[str, Any]) -> List[Tuple[str, Dict[str, Any]]]:
        """Return all real fields in order of starting bit."""
        return [
            (k, v)
            for k, v, _ in sorted(
                (
                    (k, v, parse_pos(v["pos"])[0])
                    for k, v in schema.items()
                    if k not in META_KEYS
                    and isinstance(v, dict)
                    and all(x in v for x in ("type", "bits", "pos"))
                ),
                key=lambda t: t[2]
            )
        ]

    @staticmethod
    def _validate_crc(buf: bytes, schema: Dict[str, Any]) -> Optional[str]:
        val = schema.get("validation", {}).get("crc32c")
        if not val:
            return None

        rng = val["range_bits"]
        field = val["field"]
        s, e = parse_pos(rng)

        if s != 0:
            return f"CRC32C range must start at bit 0, got {rng}"

        crc_input = buf[: (e // 8) + 1]
        comp = crc32c(crc_input)

        field_spec = schema[field]
        pkt_crc = read_uint(buf, field_spec["pos"], field_spec["bits"])

        if comp != pkt_crc:
            return f"CRC32C mismatch: computed=0x{comp:08X}, packet=0x{pkt_crc:08X}"

        return None

    # ----- PUBLIC API -----
    def decode_packet(self, buf: bytes) -> DecodeResult:
        """
        Decode buffer according to schema.
        Returns DecodeResult with decoded fields or error message.
        """
        try:
            need = (int(self.schema["total_bits"]) + 7) // 8
            if len(buf) < need:
                print(f"Buffer length: {len(buf)}, first 20 bytes: {buf[:20].hex()}")
                return DecodeResult(False, {}, f"Buffer too short: {len(buf)} < {need}")

            # check CRC
            err = self._validate_crc(buf, self.schema)
            if err:
                return DecodeResult(False, {}, err)

            ctx: Dict[str, Any] = {}

            # Pass 1: Raw reading
            with self._lock:
                fields = list(self._sorted_fields)
            for name, spec in fields:
                ctx[name] = read_generic(buf, name, spec, ctx)

            # Pass 2: Interpret dynamic values
            if VALUE_BITS_KEY in ctx and VALUE_TYPE_KEY in ctx:
                type_name = str(ctx[VALUE_TYPE_KEY])
                interpreter = INTERPRETERS.get(type_name)
                if interpreter:
                    ctx[VALUE_BITS_KEY] = interpreter(ctx[VALUE_BITS_KEY])
                else:
                    # fallback to generic interpret function
                    ctx[VALUE_BITS_KEY] = interpret_value_by_type(ctx[VALUE_BITS_KEY], type_name)

            # validation: no extra/missing fields
            allowed_fields = {name for name, _ in fields}
            extra_fields = set(ctx) - allowed_fields
            if extra_fields:
                return DecodeResult(False, ctx, f"Extra fields found in decoded data: {extra_fields}")

            missing_fields = allowed_fields - set(ctx)
            if missing_fields:
                return DecodeResult(False, ctx, f"Missing required fields: {missing_fields}")

            return DecodeResult(True, ctx, None)

        except Exception as ex:
            logger.exception("Error decoding telemetry buffer")
            return DecodeResult(False, {}, f"Exception: {ex}")

    def encode_packet(self, fields: Dict[str, Any]) -> bytes:
        """
        Encode fields to bytearray according to schema.
        Returns bytes ready for transmission.
        """
        total_bytes = (int(self.schema["total_bits"]) + 7) // 8
        b = bytearray(total_bytes)

        with self._lock:
            allowed_fields = {name for name, _ in self._sorted_fields}

        extra_fields = set(fields) - allowed_fields
        if extra_fields:
            raise ValueError(f"Unknown fields in input: {extra_fields}")

        missing_fields = allowed_fields - set(fields)
        if missing_fields:
            raise ValueError(f"Missing required fields: {missing_fields}")

        with self._lock:
            for name, spec in self._sorted_fields:
                write_generic(b, name, spec, fields[name])

        # calculate CRC
        val = self.schema.get("validation", {}).get("crc32c")
        if val:
            s, e = parse_pos(val["range_bits"])
            crc = crc32c(bytes(b[: (e // 8) + 1]))
            field = val["field"]
            fs = self.schema[field]
            s2, e2 = parse_pos(fs["pos"])
            set_bits_le(b, s2, e2, crc)

        return bytes(b)