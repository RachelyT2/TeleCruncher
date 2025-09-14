from __future__ import annotations
import os, struct, time
from typing import Dict, Any, Iterable
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

try:
    import google_crc32c
except Exception as e:
    raise SystemExit(
        "Please install google-crc32c:\n  python -m pip install google-crc32c\n"
        f"Original error: {e}"
    )

# ---------- Enums ----------
SCOPE = {"DEVICE": 0, "BLOCK": 1, "THREAD": 2}
METRIC_ID = {"TEMPERATURE": 0, "FREQUENCY": 1, "POWER": 2, "UTILIZATION": 3, "MEMORY_USAGE": 4}
VALUE_TYPE = {"FLOAT32": 0, "UINT64": 1, "INT64": 2, "BOOL": 3}
UNIT_CODE = {"C": 0, "W": 1, "%": 2, "MHz": 3, "GB": 4}

# ---------- value_bits pack/unpack ----------
def _pack_value_bits(value: Any, value_type_code: int) -> bytes:
    if value_type_code == VALUE_TYPE["FLOAT32"]:
        return struct.pack("<f", float(value)) + b"\x00"*4
    if value_type_code == VALUE_TYPE["UINT64"]:
        return struct.pack("<Q", int(value))
    if value_type_code == VALUE_TYPE["INT64"]:
        return struct.pack("<q", int(value))
    if value_type_code == VALUE_TYPE["BOOL"]:
        return (b"\x01" if bool(value) else b"\x00") + b"\x00"*7
    raise ValueError("Unknown value_type_code")

def _unpack_value_bits(b: bytes, value_type_code: int) -> float:
    if value_type_code == VALUE_TYPE["FLOAT32"]:
        return float(struct.unpack("<f", b[:4])[0])
    if value_type_code == VALUE_TYPE["UINT64"]:
        return float(struct.unpack("<Q", b)[0])
    if value_type_code == VALUE_TYPE["INT64"]:
        return float(struct.unpack("<q", b)[0])
    if value_type_code == VALUE_TYPE["BOOL"]:
        return 1.0 if b[0] == 1 else 0.0
    raise ValueError("Unknown value_type_code")

# ---------- Packet encode/decode (48 bytes) ----------
def encode_packet(*, schema_version:int, device_id_ascii:bytes, gpu_index:int, seq_no:int,
                  timestamp_ns:int, scope_code:int, block_id:int, thread_id:int,
                  metric_id_code:int, value_type_code:int, value:Any, unit_code:int,
                  scale_1eN:int) -> bytes:
    if not (0 <= block_id <= 30): raise ValueError("block_id must be in [0..30]")
    if not (0 <= thread_id <= 1024): raise ValueError("thread_id must be in [0..1024]")

    buf = bytearray()
    buf += struct.pack("<B", schema_version)
    assert len(device_id_ascii) == 8 and device_id_ascii.isascii()
    buf += device_id_ascii
    buf += struct.pack("<B", gpu_index)
    buf += struct.pack("<I", seq_no)
    buf += struct.pack("<Q", timestamp_ns)
    buf += struct.pack("<B", scope_code)
    buf += struct.pack("<H", block_id)
    buf += struct.pack("<H", thread_id)
    buf += struct.pack("<H", metric_id_code)
    buf += struct.pack("<B", value_type_code)
    buf += _pack_value_bits(value, value_type_code)
    buf += struct.pack("<B", unit_code)
    buf += struct.pack("<b", scale_1eN)
    assert len(buf) == 40
    buf += struct.pack("<I", google_crc32c.value(bytes(buf)))
    buf += b"\x00\x00\x00\x00"
    assert len(buf) == 48
    return bytes(buf)

def decode_packet(packet: bytes) -> Dict[str, Any]:
    if len(packet) != 48: raise ValueError("Packet must be exactly 48 bytes")
    body = packet[:40]
    crc_le = struct.unpack("<I", packet[40:44])[0]
    if google_crc32c.value(body) != crc_le: raise ValueError("CRC32C mismatch")
    off=0
    schema_version = struct.unpack_from("<B", body, off)[0]; off+=1
    device_id_ascii = body[off:off+8]; off+=8
    gpu_index = struct.unpack_from("<B", body, off)[0]; off+=1
    seq_no = struct.unpack_from("<I", body, off)[0]; off+=4
    timestamp_ns = struct.unpack_from("<Q", body, off)[0]; off+=8
    scope_code = struct.unpack_from("<B", body, off)[0]; off+=1
    block_id = struct.unpack_from("<H", body, off)[0]; off+=2
    thread_id = struct.unpack_from("<H", body, off)[0]; off+=2
    metric_id_code = struct.unpack_from("<H", body, off)[0]; off+=2
    value_type_code = struct.unpack_from("<B", body, off)[0]; off+=1
    value_bits = body[off:off+8]; off+=8
    unit_code = struct.unpack_from("<B", body, off)[0]; off+=1
    scale_1eN = struct.unpack_from("<b", body, off)[0]; off+=1
    raw_value = _unpack_value_bits(value_bits, value_type_code)
    value = raw_value * (10.0 ** scale_1eN)
    return dict(schema_version=schema_version,
                device_id_ascii=device_id_ascii.decode("ascii","replace"),
                gpu_index=gpu_index, seq_no=seq_no, timestamp_ns=timestamp_ns,
                scope_code=scope_code, block_id=block_id, thread_id=thread_id,
                metric_id_code=metric_id_code, value_type_code=value_type_code,
                value=value, unit_code=unit_code, scale_1eN=scale_1eN)

# ---------- I/O ----------
def write_binary(path: str, data: bytes) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f: f.write(data)

def read_binary_packets(path: str):
    with open(path, "rb") as f: blob = f.read()
    if len(blob) % 48 != 0: raise ValueError("File size is not a multiple of 48 bytes")
    for i in range(0, len(blob), 48):
        yield blob[i:i+48]

def decode_file_to_df(path: str) -> pd.DataFrame:
    rows=[]
    for pkt in read_binary_packets(path):
        d = decode_packet(pkt)
        if d["metric_id_code"] != METRIC_ID["UTILIZATION"]: continue
        ts = pd.to_datetime(d["timestamp_ns"], unit="ns", utc=True)
        rows.append(dict(timestamp=ts, gpu_utilization=d["value"],
                         device_id=d["device_id_ascii"], gpu_index=d["gpu_index"],
                         seq_no=d["seq_no"]))
    return pd.DataFrame(rows).sort_values("timestamp")

# ---------- Pattern builder (for "hand-drawn" look) ----------
def _segment_linear(start: float, end: float, n: int) -> np.ndarray:
    return np.linspace(start, end, n, dtype=float)

def _segment_peak(base: float, peak: float, up: int, down: int) -> np.ndarray:
    return np.concatenate([_segment_linear(base, peak, up),
                           _segment_linear(peak, base, down)])

def build_varied_utilization(seconds: int, seed: int = 42) -> np.ndarray:
    """
    Create a varied utilization profile:
    small bump → tall sharp spike → medium spike →
    valley → slow rise to peak → choppy flat → late spike → tail.
    """
    rng = np.random.default_rng(seed)
    parts = []
    # 1) Small bump
    parts.append(_segment_peak(20, 45, 300, 240))          # ~9min
    parts.append(_segment_linear(45, 25, 120))             # 2min
    # 2) Tall sharp spike
    parts.append(_segment_peak(25, 95, 180, 180))          # 6min spike
    # 3) Medium spike
    parts.append(_segment_peak(20, 60, 150, 210))          # 6min
    # 4) Short valley then slow rise
    parts.append(_segment_linear(22, 15, 90))              # 1.5min down
    parts.append(_segment_linear(15, 80, 420))             # 7min slow rise
    parts.append(_segment_linear(80, 35, 120))             # drop
    # 5) Flat with noise
    flat = 35 + rng.normal(0, 2, 600)                      # 10min choppy
    parts.append(flat)
    # 6) Late spike
    parts.append(_segment_peak(38, 85, 150, 210))          # ~6min
    # 7) Short tail
    parts.append(_segment_linear(40, 30, 180))             # 3min

    util = np.concatenate(parts)
    if util.size < seconds:
        tail = 30 + rng.normal(0, 3, seconds - util.size)
        util = np.concatenate([util, tail])
    else:
        util = util[:seconds]

    # Light smoothing + clip to [0,100]
    # (adds "hand-drawn" look but keeps it stable)
    util = np.clip(util, 0, 100)
    return util

# ---------- Synthesis ----------
def generate_utilization_day(*, device_id:str="GPU00001", gpu_index:int=0,
                             start_iso_utc:str|None="2025-09-08T00:00:00Z",
                             seconds:int=24*60*60, seed:int=42,
                             pattern="varied") -> bytes:
    start_ns = int(pd.Timestamp(start_iso_utc).tz_convert("UTC").value) if start_iso_utc else int(time.time_ns())
    assert len(device_id) == 8, "device_id must be exactly 8 ASCII chars"
    did = device_id.encode("ascii")

    if pattern == "varied":
        util = build_varied_utilization(seconds, seed=seed)
    else:
        # fallback: daily sine wave + noise
        np.random.seed(seed)
        t = np.arange(seconds)
        util = 55 + 25*np.sin(2*np.pi * t / 3600) + np.random.normal(0, 8, size=seconds)
        util = np.clip(util, 0, 100)

    packets = bytearray()
    for i in range(seconds):
        packets += encode_packet(
            schema_version=1, device_id_ascii=did, gpu_index=gpu_index, seq_no=i,
            timestamp_ns=start_ns + i*1_000_000_000, scope_code=SCOPE["DEVICE"],
            block_id=0, thread_id=0, metric_id_code=METRIC_ID["UTILIZATION"],
            value_type_code=VALUE_TYPE["FLOAT32"], value=float(util[i]),
            unit_code=UNIT_CODE["%"], scale_1eN=0
        )
    return bytes(packets)

# ---------- Main ----------
def main():
    out_dir = "analysis/out"; os.makedirs(out_dir, exist_ok=True)
    bin_path = os.path.join(out_dir, "telemetry_util_24h.bin")
    csv_path = os.path.join(out_dir, "telemetry_util_24h.csv")

    print("Generating varied-shape utilization and writing binary…")
    blob = generate_utilization_day(pattern="varied", seconds=24*60*60, seed=42)
    write_binary(bin_path, blob)
    print(f"Saved binary: {bin_path} ({len(blob)//48} packets)")

    print("Decoding to DataFrame + saving CSV…")
    df = decode_file_to_df(bin_path)
    df.to_csv(csv_path, index=False)
    print(f"Saved CSV: {csv_path} (rows={len(df)})")

    # ---- Quick plot: 'max per minute' to emphasize peaks ----
    s = df.set_index("timestamp")["gpu_utilization"].resample("1min").max()
    plt.figure(figsize=(11, 4.5))
    plt.plot(s.index, s.values, linewidth=2.0)  
    plt.title("GPU Utilization — Max per Minute (Varied Pattern)")
    plt.xlabel("Time"); plt.ylabel("Utilization (%)")
    plt.tight_layout()
    plt.show()

if __name__ == "__main__":
    main()
