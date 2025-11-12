
from __future__ import annotations
import struct, time
from pathlib import Path
from typing import Any, Dict
import numpy as np, pandas as pd, matplotlib.pyplot as plt

import google_crc32c

# ---------- Enums ----------
from enum import IntEnum
class Scope(IntEnum): DEVICE=0; BLOCK=1; THREAD=2
class Metric(IntEnum): TEMPERATURE=0; FREQUENCY=1; POWER=2; UTILIZATION=3; MEMORY_USAGE=4
class ValueType(IntEnum): FLOAT32=0; UINT64=1; INT64=2; BOOL=3
class Unit(IntEnum): C=0; W=1; PCT=2; MHz=3; GB=4

# ---------- value pack/unpack ----------
_PACK = {
    ValueType.FLOAT32: lambda v: struct.pack("<f", float(v)) + b"\0"*4,
    ValueType.UINT64:  lambda v: struct.pack("<Q", int(v)),
    ValueType.INT64:   lambda v: struct.pack("<q", int(v)),
    ValueType.BOOL:    lambda v: (b"\1" if v else b"\0") + b"\0"*7,
}
_UNPACK = {
    ValueType.FLOAT32: lambda b: float(struct.unpack("<f", b[:4])[0]),
    ValueType.UINT64:  lambda b: float(struct.unpack("<Q", b)[0]),
    ValueType.INT64:   lambda b: float(struct.unpack("<q", b)[0]),
    ValueType.BOOL:    lambda b: 1.0 if b[0]==1 else 0.0,
}
def _pack_value(value:Any, t:ValueType)->bytes: return _PACK[t](value)
def _unpack_value(b:bytes, t:ValueType)->float: return _UNPACK[t](b)

# ---------- Packet encode/decode ----------
def encode_packet(*, schema_version:int, device_id_ascii:bytes, gpu_index:int, seq_no:int,
                  timestamp_ns:int, scope:Scope, block_id:int, thread_id:int,
                  metric:Metric, vtype:ValueType, value:Any, unit:Unit, scale_1eN:int) -> bytes:
    buf  = struct.pack("<B", schema_version)
    buf += device_id_ascii; buf += struct.pack("<B", gpu_index)
    buf += struct.pack("<I", seq_no); buf += struct.pack("<Q", timestamp_ns)
    buf += struct.pack("<BHHH", scope, block_id, thread_id, metric)
    buf += struct.pack("<B", vtype); buf += _pack_value(value, vtype)
    buf += struct.pack("<Bb", unit, scale_1eN)
    crc  = struct.pack("<I", google_crc32c.value(buf))
    return buf + crc + b"\0\0\0\0"

def decode_packet(pkt:bytes) -> Dict[str,Any]:
    body, crc = pkt[:40], struct.unpack("<I", pkt[40:44])[0]
    if google_crc32c.value(body)!=crc: raise ValueError("CRC mismatch")
    off=0; sv=body[off]; off+=1
    did=body[off:off+8].decode("ascii"); off+=8
    gi, = struct.unpack_from("<B", body, off); off+=1
    seq, = struct.unpack_from("<I", body, off); off+=4
    ts, = struct.unpack_from("<Q", body, off); off+=8
    scope, block, thread, metric = struct.unpack_from("<BHHH", body, off); off+=7
    vtype=ValueType(body[off]); off+=1
    vb=body[off:off+8]; off+=8
    unit, scale = struct.unpack_from("<Bb", body, off)
    val=_unpack_value(vb,vtype)*(10**scale)
    return dict(schema_version=sv, device_id=did, gpu_index=gi, seq_no=seq, timestamp_ns=ts,
                scope=scope, block_id=block, thread_id=thread, metric=metric,
                vtype=vtype, value=val, unit=unit, scale_1eN=scale)

# ---------- I/O ----------
def write_binary(path:Path, data:bytes)->None:
    path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)

def read_packets(path:Path): 
    blob=path.read_bytes()
    if len(blob)%48: raise ValueError("bad file size")
    for i in range(0,len(blob),48): yield blob[i:i+48]

def decode_file_to_df(path:Path)->pd.DataFrame:
    rows=[dict(timestamp=pd.to_datetime(d["timestamp_ns"],unit="ns",utc=True),
               gpu_utilization=d["value"], device_id=d["device_id"],
               gpu_index=d["gpu_index"], seq_no=d["seq_no"])
          for pkt in read_packets(path)
          if (d:=decode_packet(pkt))["metric"]==Metric.UTILIZATION]
    return pd.DataFrame(rows).sort_values("timestamp")

# ---------- Pattern ----------
def _seg_lin(a,b,n): return np.linspace(a,b,n,float)
def _seg_peak(base,peak,up,down): return np.r_[ _seg_lin(base,peak,up), _seg_lin(peak,base,down)]

def build_varied_utilization(seconds:int, seed:int=42)->np.ndarray:
    rng=np.random.default_rng(seed); parts=[]
    parts += [_seg_peak(20,45,300,240), _seg_lin(45,25,120),
              _seg_peak(25,95,180,180), _seg_peak(20,60,150,210),
              _seg_lin(22,15,90), _seg_lin(15,80,420), _seg_lin(80,35,120),
              35+rng.normal(0,2,600), _seg_peak(38,85,150,210), _seg_lin(40,30,180)]
    util=np.concatenate(parts)
    if util.size<seconds: util=np.r_[util, 30+rng.normal(0,3,seconds-util.size)]
    return np.clip(util[:seconds],0,100)

# ---------- Synthesis ----------
def generate_utilization_day(*, device_id="GPU00001", gpu_index=0,
                             start_iso="2025-09-08T00:00:00Z", seconds=86400, seed=42,
                             pattern="varied")->bytes:
    start_ns=int(pd.Timestamp(start_iso).tz_convert("UTC").value) if start_iso else time.time_ns()
    did=device_id.encode("ascii")
    util = build_varied_utilization(seconds,seed) if pattern=="varied" else \
           np.clip(55+25*np.sin(2*np.pi*np.arange(seconds)/3600)+np.random.normal(0,8,seconds),0,100)
    return b"".join(encode_packet(schema_version=1, device_id_ascii=did, gpu_index=gpu_index,
                                  seq_no=i, timestamp_ns=start_ns+i*1_000_000_000,
                                  scope=Scope.DEVICE, block_id=0, thread_id=0,
                                  metric=Metric.UTILIZATION, vtype=ValueType.FLOAT32,
                                  value=float(util[i]), unit=Unit.PCT, scale_1eN=0)
                    for i in range(seconds))

# ---------- Main ----------
def main():
    out=Path("analysis/out"); binp, csvp = out/"telemetry.bin", out/"telemetry.csv"
    blob=generate_utilization_day(seconds=1000000); write_binary(binp,blob)
    df=decode_file_to_df(binp); df.to_csv(csvp,index=False)
    df.set_index("timestamp")["gpu_utilization"].resample("1min").max().plot(figsize=(11,4.5),lw=2,
                                                                             title="GPU Utilization — Max per Minute")
    plt.ylabel("Utilization (%)"); plt.tight_layout(); plt.show()

if __name__=="__main__": main()
