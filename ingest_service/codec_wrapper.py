# import os
# import json
# from datetime import datetime
# from typing import List, Dict, Any, Optional


# def _bits_to_bytes(bits: int) -> int:
#     if bits % 8 != 0:
#         raise ValueError(f"bits ({bits}) must be divisible by 8")
#     return bits // 8


# class CodecWrapper:
#     """
#     Decode קבצים בינאריים לפי schema.json חיצוני.

#     decode(payload: bytes) -> List[Dict]  -- מחזיר רשימה של רשומות מפוענחות.
#     אם payload מכיל רשומה אחת יחזור מערך עם פריט יחיד.
#     הקוד מטפל ב־partial buffering (tail) בעזרת instance.buffer.
#     """

#     def __init__(self, schema_file: Optional[str] = None):
#         if schema_file is None:
#             schema_file = os.path.join(os.path.dirname(__file__), "schema.json")
#         if not os.path.exists(schema_file):
#             raise FileNotFoundError(f"Schema file not found: {schema_file}")

#         with open(schema_file, "r", encoding="utf-8") as f:
#             self.schema = json.load(f)

#         # precompute per-field sizes and total record size
#         self.fields = []
#         total = 0
#         for name, info in self.schema.items():
#             ftype = info["type"]
#             if ftype == "string":
#                 size = int(info["length"])
#             elif ftype == "int":
#                 size = _bits_to_bytes(int(info["bits"]))
#             elif ftype == "float":
#                 size = _bits_to_bytes(int(info["precision_bits"]))
#             elif ftype == "bool":
#                 size = 1
#             elif ftype == "enum":
#                 size = 1
#             elif ftype == "time":
#                 size = _bits_to_bytes(int(info["bits"]))
#             else:
#                 raise ValueError(f"Unsupported field type: {ftype} (field {name})")

#             self.fields.append((name, info, size))
#             total += size

#         self.record_size = total
#         # buffer to keep incomplete tail between decode() calls
#         self._buffer = b""

#     def _read_uint(self, b: bytes) -> int:
#         return int.from_bytes(b, byteorder="big", signed=False)

#     def _read_int(self, b: bytes) -> int:
#         return int.from_bytes(b, byteorder="big", signed=True)

#     def _decode_one(self, record_bytes: bytes) -> Dict[str, Any]:
#         """
#         decode single record (bytes length == self.record_size) -> dict
#         """
#         offset = 0
#         out: Dict[str, Any] = {}
#         for name, info, size in self.fields:
#             raw = record_bytes[offset:offset + size]
#             ftype = info["type"]

#             if ftype == "string":
#                 # remove trailing nulls
#                 try:
#                     val = raw.decode("utf-8").rstrip("\x00")
#                 except Exception:
#                     val = raw.decode("latin-1", errors="ignore").rstrip("\x00")
#                 out[name] = val

#             elif ftype == "int":
#                 val = self._read_int(raw)
#                 out[name] = val

#             elif ftype == "float":
#                 # encoded as unsigned integer scaled to min/max per spec
#                 precision_bits = int(info["precision_bits"])
#                 bits = precision_bits
#                 max_int = (1 << bits) - 1
#                 raw_uint = self._read_uint(raw)
#                 min_v = float(info["min"])
#                 max_v = float(info["max"])
#                 if max_int == 0:
#                     value = min_v
#                 else:
#                     value = min_v + (raw_uint / max_int) * (max_v - min_v)
#                 out[name] = round(float(value), 6)

#             elif ftype == "bool":
#                 out[name] = bool(raw[0])

#             elif ftype == "enum":
#                 idx = raw[0]
#                 values = info.get("values", [])
#                 out[name] = values[idx] if 0 <= idx < len(values) else "unknown"

#             elif ftype == "time":
#                 raw_uint = self._read_uint(raw)
#                 try:
#                  # החזרה כ־ISO string
#                     out[name] = datetime.utcfromtimestamp(raw_uint).isoformat() + "Z"
#                 except Exception:
#         # במידה וערך גדול מדי, נשמור כ־string
#                     out[name] = str(raw_uint)

#             else:
#                 out[name] = None

#             offset += size

#         return out

#     def decode(self, payload: Optional[bytes]) -> List[Dict[str, Any]]:
#         """
#         מקבל payload (bytes) — יכול להכיל 0..N רשומות רצופות.
#         מחזיר רשימה של record dicts.
#         מנהל buffer פנימי לשמירת tail אם payload לא מתחלק בדיוק בגודל רשומה.
#         """
#         if payload is None:
#             return []

#         data = self._buffer + payload
#         records: List[Dict[str, Any]] = []

#         # If record_size is 0 (shouldn't), avoid division by zero
#         if self.record_size <= 0:
#             raise RuntimeError("Computed record_size <= 0")

#         full_records = len(data) // self.record_size
#         tail_len = len(data) - full_records * self.record_size

#         for i in range(full_records):
#             start = i * self.record_size
#             end = start + self.record_size
#             rec_bytes = data[start:end]
#             rec = self._decode_one(rec_bytes)
#             records.append(rec)

#         # Save tail for next call
#         if tail_len > 0:
#             self._buffer = data[-tail_len:]
#         else:
#             self._buffer = b""

#         return records

#     def flush(self) -> Optional[Dict[str, Any]]:
#         """
#         במידה ונשאר tail קטן שלא התקבל לו המשך — ניתן לקרוא flush כדי לנסות לפרש אותו (רק אם המיישם רוצה).
#         כאן נחזיר None כי בדרך כלל לא ניתן לפרש tail חלקי.
#         """
#         if not self._buffer:
#             return None
#         # לא מנסה לפרש tail חלקי — מוחק אותו
#         self._buffer = b""
#         return None

import os
import json
from datetime import datetime, timezone
from typing import Dict, Any, Optional


def _bits_to_bytes(bits: int) -> int:
    if bits % 8 != 0:
        raise ValueError(f"bits ({bits}) must be divisible by 8")
    return bits // 8


class CodecWrapper:
    """
    מפענח רשומה בינארית אחת לפי schema.json.

    שימוש:
        codec = CodecWrapper("schema.json")
        record = codec.decode_one(payload)  # payload חייב להיות באורך record_size בדיוק
        size = codec.record_size           # אפשר להשתמש בזה בצד הלקוח לפיצול קבצים לרשומות
    """

    def __init__(self, schema_file: Optional[str] = None):
        if schema_file is None:
            schema_file = os.path.join(os.path.dirname(__file__), "schema.json")
        if not os.path.exists(schema_file):
            raise FileNotFoundError(f"Schema file not found: {schema_file}")

        # json.load שומר סדר שדות (ב־CPython 3.7+) — חשוב לקביעות הדקודינג
        with open(schema_file, "r", encoding="utf-8") as f:
            self.schema = json.load(f)

        self.fields = []   # [(name, info, size_in_bytes), ...]
        total = 0
        for name, info in self.schema.items():
            ftype = info["type"]
            if ftype == "string":
                size = int(info["length"])
            elif ftype == "int":
                size = _bits_to_bytes(int(info["bits"]))
            elif ftype == "float":
                size = _bits_to_bytes(int(info["precision_bits"]))
            elif ftype == "bool":
                size = 1
            elif ftype == "enum":
                size = 1
            elif ftype == "time":
                size = _bits_to_bytes(int(info["bits"]))
            else:
                raise ValueError(f"Unsupported field type: {ftype} (field {name})")

            self.fields.append((name, info, size))
            total += size

        if total <= 0:
            raise ValueError("Computed record_size <= 0; check schema.json")
        self.record_size = total

    # ------- readers -------

    @staticmethod
    def _read_uint_be(b: bytes) -> int:
        return int.from_bytes(b, byteorder="big", signed=False)

    @staticmethod
    def _read_int_be(b: bytes) -> int:
        return int.from_bytes(b, byteorder="big", signed=True)

    # ------- decode -------

    def _decode_one(self, record_bytes: bytes) -> Dict[str, Any]:
        """
        מפענח רשומה אחת (len == record_size) למילון Python.
        """
        if len(record_bytes) != self.record_size:
            raise ValueError(
                f"Invalid record length: expected {self.record_size}, got {len(record_bytes)}"
            )

        offset = 0
        out: Dict[str, Any] = {}

        for name, info, size in self.fields:
            raw = record_bytes[offset:offset + size]
            ftype = info["type"]

            if ftype == "string":
                # שדה מחרוזת קבוע-אורך, מרוקנים null-terminators
                try:
                    val = raw.decode("utf-8").rstrip("\x00")
                except Exception:
                    val = raw.decode("latin-1", errors="ignore").rstrip("\x00")
                out[name] = val

            elif ftype == "int":
                out[name] = self._read_int_be(raw)

            elif ftype == "float":
                # ערך כ-unsigned int scaled בין min..max
                precision_bits = int(info["precision_bits"])
                max_int = (1 << precision_bits) - 1
                raw_uint = self._read_uint_be(raw)
                min_v = float(info["min"])
                max_v = float(info["max"])
                if max_int == 0:
                    val = min_v
                else:
                    val = min_v + (raw_uint / max_int) * (max_v - min_v)
                out[name] = round(float(val), 6)

            elif ftype == "bool":
                out[name] = bool(raw[0])

            elif ftype == "enum":
                idx = raw[0]
                values = info.get("values", [])
                out[name] = values[idx] if 0 <= idx < len(values) else "unknown"

            elif ftype == "time":
                # זמן כנראה ב־epoch seconds (big-endian)
                raw_uint = self._read_uint_be(raw)
                try:
                    dt = datetime.fromtimestamp(raw_uint, tz=timezone.utc)
                    out[name] = dt.isoformat().replace("+00:00", "Z")
                except Exception:
                    # אם out-of-range — נחזיר כמחרוזת
                    out[name] = str(raw_uint)

            else:
                # לא אמור להגיע לכאן בגלל בדיקות למעלה
                out[name] = None

            offset += size

        return out

    def decode_one(self, payload: bytes) -> Dict[str, Any]:
        """
        מקבל payload בגודל record_size ומחזיר dict של רשומה אחת.
        """
        if not isinstance(payload, (bytes, bytearray)):
            raise TypeError("payload must be bytes")
        return self._decode_one(bytes(payload))
