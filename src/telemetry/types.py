import json
import os
import struct, string
from typing import Any, Dict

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
    if v.startswith("np."):        # Type defined inside numpy/dpnp
        attr = v.split(".", 1)[1] 
        TYPES[k] = getattr(np, attr)
    elif v == "bytes":
        TYPES[k] = bytes
    else:
        raise ValueError(f"Unsupported type mapping: {v}")


def read_uint(buf: bytes, pos: str, bits: int):
    """Read an unsigned integer from buffer."""
    val = read_int(buf, pos, bits, signed=False)
    return TYPES["uint64"](val) if bits > 32 else TYPES["uint32"](val)


def read_int_signed(buf: bytes, pos: str, bits: int):
    """Read a signed integer from buffer."""
    val = read_int(buf, pos, bits, signed=True)
    return TYPES["int64"](val) if bits > 32 else TYPES["int32"](val)


def read_enum(buf: bytes, pos: str, bits: int, values) -> Any:
    """Read enum by index, fallback to UNKNOWN if out of range."""
    idx = int(read_int(buf, pos, bits, signed=False))
    if 0 <= idx < len(values):
        return values[idx]
    return f"UNKNOWN({idx})"


def read_bytes_ascii(buf: bytes, pos: str, bits: int) -> str:
    b = read_bytes(buf, pos, bits)
    s = b.decode("ascii", errors="replace")
    return "".join(ch if ch in string.printable and ch not in "\r\n\t\x0b\x0c" else "?" for ch in s)


def interpret_value_by_type(u64_value: int, type_name: str):
    """Interpret integer value according to type (FLOAT32, INT64, UINT64, BOOL)."""
    tn = type_name.upper()
    if tn == "FLOAT32":
        raw = int(int(u64_value) & 0xFFFFFFFF).to_bytes(4, "little")
        #raw = int(u64_value & 0xFFFFFFFF).to_bytes(4, "little")
        return TYPES["float32"](struct.unpack("<f", raw)[0])
    if tn == "UINT64":
        return TYPES["uint64"](int(u64_value) & 0xFFFFFFFFFFFFFFFF)
    if tn == "INT64":
        v = int(u64_value) & 0xFFFFFFFFFFFFFFFF
        v = v - (1 << 64) if (v & (1 << 63)) else v
        return TYPES["int64"](v)
    if tn == "BOOL":
        return TYPES["bool"](int(u64_value) & 1)
    return TYPES["uint64"](int(u64_value))


def read_generic(buf: bytes, name: str, spec: Dict[str, Any], ctx: Dict[str, Any]) -> Any:
    """Read a generic field from buffer based on its type and spec."""
    t = spec["type"]
    bits = int(spec["bits"])
    pos = spec["pos"]

    if t == "bytes":
        val = read_bytes_ascii(buf, pos, bits) if "ascii" in name.lower() else read_bytes(buf, pos, bits)
        if isinstance(val, str) and not all(32 <= ord(ch) <= 126 for ch in val):
            raise ValueError(f"bytes field '{name}' contains invalid ASCII chars: {val}")

    elif t == "enum":
        vals = spec.get("values", [])
        val = read_enum(buf, pos, bits, vals)
        if isinstance(val, str) and val.upper() not in (v.upper() for v in vals):
            raise ValueError(f"Enum field '{name}' has invalid value '{val}'")

    elif t.startswith("uint") or t.startswith("int") or t == "bool":
        val = read_int_signed(buf, pos, bits) if t.startswith("int") else read_uint(buf, pos, bits)
        min_val, max_val = spec.get("min"), spec.get("max")
        if min_val is not None and val < min_val:
            raise ValueError(f"Field '{name}' value {val} below min {min_val}")
        if max_val is not None and val > max_val:
            raise ValueError(f"Field '{name}' value {val} above max {max_val}")

    else:
        val = read_uint(buf, pos, bits)  # fallback

    return val



def write_bytes_field(buf: bytearray, spec: Dict[str, Any], val: bytes | str):
    """Write byte-aligned field to buffer, enforcing exact length from spec."""
    bits = int(spec["bits"])
    s, e = parse_pos(spec["pos"])
    
    if s % 8 != 0 or bits % 8 != 0:
        raise ValueError(
            f"bytes field '{spec.get('name', '?')}' must be byte-aligned: start_bit={s}, bits={bits}"
        )

    # convert to bytes
    byt = val.encode("ascii") if isinstance(val, str) else bytes(val)
    ln = bits // 8

    # check exact length
    if len(byt) != ln:
        raise ValueError(
            f"bytes field '{spec.get('name', '?')}' length mismatch: "
            f"expected {ln} bytes, got {len(byt)}"
        )

    # write to the appropriate location
    buf[s // 8 : s // 8 + ln] = byt


def write_enum_field(buf: bytearray, spec: Dict[str, Any], val: str):
    """Write enum field to buffer (case-insensitive)."""
    bits = int(spec["bits"])
    s, e = parse_pos(spec["pos"])
    vals = spec.get("values", [])
    matches = [v for v in vals if v.upper() == str(val).upper()]
    if not matches:
        raise ValueError(f"Unknown enum value '{val}' for field '{spec.get('name', '?')}'")
    idx = vals.index(matches[0])
    set_bits_le(buf, s, e, idx)


def write_int_field(buf: bytearray, spec: Dict[str, Any], val: int | bool):
    """Write integer or boolean field to buffer, validating range."""
    bits = int(spec["bits"])
    s, e = parse_pos(spec["pos"])
    if isinstance(val, (bool, TYPES["bool"])):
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
    """Write a generic field to buffer according to its type."""
    t = spec["type"]
    if t == "bytes":
        write_bytes_field(buf, spec, val)
    elif t == "enum":
        write_enum_field(buf, spec, val)
    elif t.startswith("uint") or t.startswith("int") or t == "bool":
        write_int_field(buf, spec, val)
    else:
        write_int_field(buf, spec, val)  # fallback