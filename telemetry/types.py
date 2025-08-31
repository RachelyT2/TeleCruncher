import struct, string
from typing import Any, Dict
from .bitops import read_int, read_bytes
import struct

# Registry maps logical type name -> reader function

def read_uint(buf: bytes, pos: str, bits: int) -> int:
    return read_int(buf, pos, bits, signed=False)

def read_int_signed(buf: bytes, pos: str, bits: int) -> int:
    return read_int(buf, pos, bits, signed=True)

def read_enum(buf: bytes, pos: str, bits: int, values) -> Any:
    idx = read_int(buf, pos, bits, signed=False)
    if 0 <= idx < len(values): return values[idx]
    return f"UNKNOWN({idx})"

def read_bytes_ascii(buf: bytes, pos: str, bits: int) -> str:
    b = read_bytes(buf, pos, bits)
    s = b.decode("ascii", errors="replace")
    # sanitize control chars
    return "".join(ch if ch in string.printable and ch not in "\r\n\t\x0b\x0c" else "?" for ch in s)


def interpret_value_by_type(u64_value: int, type_name: str):
    tn = type_name.upper()
    if tn == "FLOAT32":
        raw = u64_value & 0xFFFFFFFF  # רק 32 ביטים תחתונים
        return struct.unpack("<f", struct.pack("<I", raw))[0]
    if tn == "UINT64":
        return u64_value & 0xFFFFFFFFFFFFFFFF
    if tn == "INT64":
        val = u64_value & 0xFFFFFFFFFFFFFFFF
        if val & (1 << 63):
            return val - (1 << 64)   # ממיר לשלם חתום
        return val
    if tn == "BOOL":
        return u64_value != 0
    return u64_value


def read_generic(buf: bytes, name: str, spec: Dict[str, Any], ctx: Dict[str, Any]) -> Any:
    t = spec["type"]
    bits = int(spec["bits"])
    pos = spec["pos"]
    if t == "bytes":
        # default: ascii for fields whose name includes 'ascii', else raw hex string
        if "ascii" in name.lower():
            return read_bytes_ascii(buf, pos, bits)
        return read_bytes(buf, pos, bits)
    if t == "enum":
        return read_enum(buf, pos, bits, spec.get("values", []))
    if t.startswith("uint"):
        return read_uint(buf, pos, bits)
    if t.startswith("int"):
        return read_int_signed(buf, pos, bits)
    return read_uint(buf, pos, bits)  # fallback
