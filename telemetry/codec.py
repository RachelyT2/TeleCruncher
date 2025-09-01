from dataclasses import dataclass
from typing import Dict, Any, Optional, List
from .schema import get_schema, parse_pos
from .crc32c import crc32c
from .types import read_generic, interpret_value_by_type
from .bitops import set_bits_le
import struct

META_KEYS = {"schema_name","endianness","total_bits","validation"}

@dataclass
class DecodeResult:
    ok: bool
    data: Dict[str, Any]
    error: Optional[str] = None

def _iter_fields_sorted(schema: Dict[str, Any]) -> List[tuple[str, Dict[str, Any]]]:
    # Iterate only real fields (have type/bits/pos), sorted by start bit
    items = []
    for k, v in schema.items():
        if k in META_KEYS: continue
        if not isinstance(v, dict): continue
        if all(x in v for x in ("type","bits","pos")):
            s, e = parse_pos(v["pos"])
            items.append((k, v, s))
    items.sort(key=lambda t: t[2])
    return [(k, v) for (k, v, _) in items]

def _validate_crc(buf: bytes, schema: Dict[str, Any]) -> Optional[str]:
    val = schema.get("validation",{}).get("crc32c")
    if not val: return None
    rng = val["range_bits"]
    field = val["field"]
    s, e = parse_pos(rng)
    crc_input = buf[: (e // 8) + 1]
    comp = crc32c(crc_input)
    # read packet field generically
    field_spec = schema[field]
    from .types import read_uint
    pkt_crc = read_uint(buf, field_spec["pos"], field_spec["bits"])
    if comp != pkt_crc:
        return f"CRC32C mismatch: computed=0x{comp:08X}, packet=0x{pkt_crc:08X}"
    return None



def decode_packet(buf: bytes, schema_path: str | None = None) -> DecodeResult:
    try:
        SCHEMA = get_schema(schema_path)
        need = (int(SCHEMA["total_bits"]) + 7)//8
        if len(buf) < need:
            return DecodeResult(False, {}, f"Buffer too short: {len(buf)} < {need}")

        # err = _validate_crc(buf, SCHEMA)
        # if err:
        #     return DecodeResult(False, {}, err)

        out: Dict[str, Any] = {"schema_name": SCHEMA.get("schema_name")}

        # מעבר ראשון: קוראים כל שדה לפי type/bits/pos
        ctx: Dict[str, Any] = {}
        for name, spec in _iter_fields_sorted(SCHEMA):
            ctx[name] = read_generic(buf, name, spec, ctx)

        # מעבר שני: כלל מובנה לסכמה שלך (בלי "interpret"):
        if "value_bits" in ctx and "value_type" in ctx:
            out["value"] = interpret_value_by_type(ctx["value_bits"], str(ctx["value_type"]))

        # מאחדים גם את הערכים הגולמיים
        out.update(ctx)
        return DecodeResult(True, out, None)
    except Exception as ex:
        return DecodeResult(False, {}, f"Exception: {ex}")




# Optional: a small, generic encoder for fields that are simple ints/enums/bytes (no TLV here)
def encode_packet(fields: Dict[str, Any], schema_path: str | None = None) -> bytes:
    SCHEMA = get_schema(schema_path)
    total_bytes = (int(SCHEMA["total_bits"]) + 7)//8
    b = bytearray(total_bytes)
    # write simple fields
    for name, spec in _iter_fields_sorted(SCHEMA):
        if name not in fields: continue
        t = spec["type"]; bits = int(spec["bits"]); s, e = parse_pos(spec["pos"])
        val = fields[name]
        if t == "bytes":
            if s % 8 != 0 or bits % 8 != 0:
                raise ValueError(f"bytes field {name} must be byte-aligned")
            byt = val.encode("ascii","replace") if isinstance(val,str) else bytes(val)
            ln = bits // 8
            byt = (byt + b"\x00"*ln)[:ln]
            b[s//8:s//8+ln] = byt
        else:
            if isinstance(val, bool):
                val = 1 if val else 0
            if isinstance(val, str) and t == "enum":
                # map string to index if enum
                vals = spec.get("values",[])
                try:
                    val = vals.index(val)
                except ValueError:
                    raise ValueError(f"Unknown enum value {val} for field {name}")
            set_bits_le(b, s, e, int(val))
    # compute CRC if rule exists
    val = SCHEMA.get("validation",{}).get("crc32c")
    if val:
        s, e = parse_pos(val["range_bits"])
        crc = crc32c(bytes(b[: (e // 8) + 1]))
        field = val["field"]
        fs = SCHEMA[field]; s2, e2 = parse_pos(fs["pos"])
        set_bits_le(b, s2, e2, crc)
    return bytes(b)
