
import struct, string
from typing import Any, Dict
from .bitops import read_int, read_bytes, set_bits_le
from .schema import parse_pos

def read_uint(buf: bytes, pos: str, bits: int) -> int:
    """Read an unsigned integer from buffer."""
    return read_int(buf, pos, bits, signed=False)

def read_int_signed(buf: bytes, pos: str, bits: int) -> int:
    """Read a signed integer from buffer."""
    return read_int(buf, pos, bits, signed=True)

# def read_enum(buf: bytes, pos: str, bits: int, values) -> Any:
#     """Read enum by index, fallback to UNKNOWN if out of range."""
#     idx = read_int(buf, pos, bits, signed=False)
#     if 0 <= idx < len(values):
#         return values[idx]
#     return f"UNKNOWN({idx})"


def read_enum(buf: bytes, pos: str, bits: int, values) -> str:
    """Read enum by index; if out of range, return 'UNKNOWN(n)'."""
    idx = read_int(buf, pos, bits, signed=False)
    return values[idx] if 0 <= idx < len(values) else f"UNKNOWN({idx})"


# def read_bytes_ascii(buf: bytes, pos: str, bits: int) -> str:
#     """Read bytes and decode as sanitized ASCII string."""
#     b = read_bytes(buf, pos, bits)
#     s = b.decode("ascii", errors="replace")
#     return "".join(ch if ch in string.printable and ch not in "\r\n\t\x0b\x0c" else "?" for ch in s)

def read_bytes_ascii(buf: bytes, pos: str, bits: int) -> str:
    b = read_bytes(buf, pos, bits)
    b = b.rstrip(b"\x00")  
    try:
        return b.decode("ascii")  
    except UnicodeDecodeError as e:
        raise ValueError(f"bytes field contains non-ASCII data: {e}")

def interpret_value_by_type(u64_value: int, type_name: str):
    """Interpret integer value according to type (FLOAT32, INT64, UINT64, BOOL)."""
    tn = type_name.upper()
    if tn == "FLOAT32":
        raw = (u64_value & 0xFFFFFFFF).to_bytes(4, "little")
        return struct.unpack("<f", raw)[0]
    if tn == "UINT64":
        return u64_value & 0xFFFFFFFFFFFFFFFF
    if tn == "INT64":
        v = u64_value & 0xFFFFFFFFFFFFFFFF
        return v - (1 << 64) if (v & (1 << 63)) else v
    if tn == "BOOL":
        return bool(u64_value & 1)
    return u64_value

# def read_generic(buf: bytes, name: str, spec: Dict[str, Any], ctx: Dict[str, Any]) -> Any:
#     """Read a generic field from buffer based on its type and spec."""
#     t = spec["type"]
#     bits = int(spec["bits"])
#     pos = spec["pos"]

#     if t == "bytes":
#         val = read_bytes_ascii(buf, pos, bits) if "ascii" in name.lower() else read_bytes(buf, pos, bits)
#         if isinstance(val, str) and not all(32 <= ord(ch) <= 126 for ch in val):
#             raise ValueError(f"bytes field '{name}' contains invalid ASCII chars: {val}")

#     elif t == "enum":
#         vals = spec.get("values", [])
#         val = read_enum(buf, pos, bits, vals)
#         if val.upper() not in (v.upper() for v in vals):
#             raise ValueError(f"Enum field '{name}' has invalid value '{val}'")

#     elif t.startswith("uint") or t.startswith("int") or t == "bool":
#         val = read_int_signed(buf, pos, bits) if t.startswith("int") else read_uint(buf, pos, bits)
#         min_val, max_val = spec.get("min"), spec.get("max")
#         if min_val is not None and val < min_val:
#             raise ValueError(f"Field '{name}' value {val} below min {min_val}")
#         if max_val is not None and val > max_val:
#             raise ValueError(f"Field '{name}' value {val} above max {max_val}")

#     else:
#         val = read_uint(buf, pos, bits)  # fallback

#     return val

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
        val = read_enum(buf, pos, bits, vals)  # לא זורקים חריגה על UNKNOWN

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
    """Write byte-aligned field to buffer."""
    bits = int(spec["bits"])
    s, e = parse_pos(spec["pos"])
    if s % 8 != 0 or bits % 8 != 0:
        raise ValueError(f"bytes field '{spec.get('name', '?')}' must be byte-aligned: start_bit={s}, bits={bits}")
    byt = val.encode("ascii", "replace") if isinstance(val, str) else bytes(val)
    ln = bits // 8
    buf[s // 8 : s // 8 + ln] = (byt + b"\x00" * ln)[:ln]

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
    val_int = 1 if val is True else 0 if val is False else int(val)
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