import json
import os
import struct
import string
from typing import Any, Dict, Union

try:
    import dpnp as np
except ImportError:
    import numpy as np

from .bitops import read_int, read_bytes, set_bits_le
from .schema import parse_pos

# --- Load types from JSON ---
_here = os.path.dirname(__file__)
with open(os.path.join(_here, "../schemas/types.json"), "r", encoding="utf-8") as f:
    _raw_types = json.load(f)

TYPES: dict[str, type] = {}
for k, v in _raw_types.items():
    if v.startswith("np."):
        attr = v.split(".", 1)[1]
        TYPES[k] = getattr(np, attr)
    elif v == "bytes":
        TYPES[k] = bytes
    else:
        raise ValueError(f"Unsupported type mapping: {v}")


def interpret_value_by_type(u64_value: int, type_name: str, na_value: int = None):
    """Interpret integer value according to type with NA support, safely with numpy types."""
    tn = type_name.upper()

    # Handle NA
    if na_value is not None and u64_value == na_value:
        return None

    if tn == "FLOAT32":
        raw = (int(u64_value) & 0xFFFFFFFF).to_bytes(4, "little")
        return TYPES["float32"](struct.unpack("<f", raw)[0])

    elif tn == "UINT64":
        return TYPES["uint64"](u64_value & 0xFFFFFFFFFFFFFFFF)

    elif tn == "INT64":
        v = int(u64_value & 0xFFFFFFFFFFFFFFFF)
        if v & (1 << 63):
            v -= (1 << 64)
        return TYPES["int64"](v)  # החזרה ל-numpy int64

    elif tn == "UINT32":
        return TYPES["uint32"](u64_value & 0xFFFFFFFF)

    elif tn == "UINT16":
        return TYPES["uint16"](u64_value & 0xFFFF)

    elif tn == "BOOL":
        return TYPES["bool"](int(u64_value) & 1)

    else:
        return TYPES["uint64"](u64_value)


def read_uint(buf: bytes, pos: str, bits: int):
    val = read_int(buf, pos, bits, signed=False)
    return TYPES["uint64"](val) if bits > 32 else TYPES["uint32"](val)


def read_int_signed(buf: bytes, pos: str, bits: int):
    val = read_int(buf, pos, bits, signed=True)
    return TYPES["int64"](val) if bits > 32 else TYPES["int32"](val)


def read_enum(buf: bytes, pos: str, bits: int, values) -> Any:
    idx = int(read_int(buf, pos, bits, signed=False))
    if not (0 <= idx < len(values)):
        raise ValueError(f"Invalid enum index {idx} for field at pos {pos}")
    return values[idx]


def read_bytes_ascii(buf: bytes, pos: str, bits: int) -> str:
    b = read_bytes(buf, pos, bits)
    
    s = b.decode("ascii", errors="replace")
    return "".join(ch if ch in string.printable and ch not in "\r\n\t\x0b\x0c" else "?" for ch in s)


def read_generic(buf: bytes, name: str, spec: Dict[str, Any], ctx: Dict[str, Any]) -> Any:
    """Read a generic field from buffer based on type, NA, min/max, and enum/ASCII."""
    t = spec["type"]
    bits = int(spec["bits"])
    pos = spec["pos"]
    na_value = spec.get("na_value")

    if t == "bytes":
        val = read_bytes_ascii(buf, pos, bits) if "ascii" in name.lower() else read_bytes(buf, pos, bits)
        if isinstance(val, str) and not all(32 <= ord(ch) <= 126 for ch in val):
            raise ValueError(f"bytes field '{name}' contains invalid ASCII chars: {val}")

    elif t == "enum":
        vals = spec.get("values", [])
        val = read_enum(buf, pos, bits, vals)

    elif t.startswith("uint") or t.startswith("int") or t == "bool":
        val = read_int_signed(buf, pos, bits) if t.startswith("int") else read_uint(buf, pos, bits)

        # NA handling
        if na_value is not None and val == na_value:
            return None

        # min/max validation
        min_val, max_val = spec.get("min"), spec.get("max")
        na_value = spec.get("na_value")
        if na_value is not None and val == na_value:
            return None
        if min_val is not None and val < min_val:
            raise ValueError(f"Field '{name}' value {val} below min {min_val}")
        if max_val is not None and val > max_val:
            raise ValueError(f"Field '{name}' value {val} above max {max_val}")

    else:
        val = read_uint(buf, pos, bits)

    return val


def write_bytes_field(buf: bytearray, spec: Dict[str, Any], val: bytes | str):
    bits = int(spec["bits"])
    s, e = parse_pos(spec["pos"])

    if s % 8 != 0 or bits % 8 != 0:
        raise ValueError(f"bytes field '{spec.get('name', '?')}' must be byte-aligned: start_bit={s}, bits={bits}")

    byt = val.encode("ascii") if isinstance(val, str) else bytes(val)
    ln = bits // 8

    if len(byt) != ln:
        raise ValueError(f"bytes field '{spec.get('name', '?')}' length mismatch: expected {ln} bytes, got {len(byt)}")

    buf[s // 8 : s // 8 + ln] = byt


def write_enum_field(buf: bytearray, spec: Dict[str, Any], val: Union[str, int]):
    bits = int(spec["bits"])
    s, e = parse_pos(spec["pos"])
    vals = spec.get("values", [])

    # if the user gave an index
    if isinstance(val, int):
        if 0 <= val < len(vals):
            idx = val
        else:
            raise ValueError(f"Enum index {val} out of range for field '{spec.get('name', '?')}'")
    else:
        # if the user gave a string
        matches = [v for v in vals if v.upper() == str(val).upper()]
        if not matches:
            raise ValueError(f"Unknown enum value '{val}' for field '{spec.get('name', '?')}'")
        idx = vals.index(matches[0])

    set_bits_le(buf, s, e, idx)


def write_int_field(buf: bytearray, spec: Dict[str, Any], val: int | bool):
    bits = int(spec["bits"])
    s, e = parse_pos(spec["pos"])
    na_value = spec.get("na_value")

    if val is None:
        if na_value is None:
            raise ValueError(f"No NA value defined for field '{spec.get('name', '?')}'")
        val_int = na_value
    elif isinstance(val, (bool, TYPES["bool"])):
        val_int = 1 if val else 0
    else:
        val_int = int(val)

    min_val, max_val = spec.get("min"), spec.get("max")
    if min_val is not None and val_int < min_val:
        raise ValueError(f"Value {val_int} smaller than minimum {min_val}")
    if max_val is not None and val_int > max_val:
        raise ValueError(f"Value {val_int} greater than maximum {max_val}")

    set_bits_le(buf, s, e, val_int)


def write_generic(buf: bytearray, name: str, spec: Dict[str, Any], val: Any):
    """Write a generic field to buffer according to its type with NA support."""
    t = spec["type"]
    if t == "bytes":
        write_bytes_field(buf, spec, val)
    elif t == "enum":
        write_enum_field(buf, spec, val)
    elif t.startswith("uint") or t.startswith("int") or t == "bool":
        write_int_field(buf, spec, val)
    else:
        write_int_field(buf, spec, val)  # fallback
