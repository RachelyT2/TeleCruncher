import time
import threading
import pandas as pd
from collections import defaultdict
from src.telemetry.schema_loader import SCHEMA_AGG


class TelemetryAggregator:
    def __init__(self, db_writer, flush_interval: int = 60, bucket_seconds: int = 60):
        self.db_writer = db_writer
        self.flush_interval = flush_interval
        self.bucket_seconds = bucket_seconds
        self.buckets = defaultdict(list)
        self._stop = threading.Event()
        self._lock = threading.Lock()

        t = threading.Thread(target=self._loop, daemon=True)
        t.start()

    def add_record(self, table_name: str, record: dict, schema_id: int):
        ts_ns = record.get("timestamp_ns", int(time.time() * 1e9))
        ts_s = ts_ns // 1_000_000_000
        bucket_time = (ts_s // self.bucket_seconds) * self.bucket_seconds
        key = (table_name, schema_id, bucket_time)

        with self._lock:
            record["_bucket_start_ns"] = int(bucket_time * 1_000_000_000)
            self.buckets[key].append(record)

    def _loop(self):
        while not self._stop.is_set():
            time.sleep(self.flush_interval)
            try:
                self.flush()
            except Exception as e:
                print(f"AGG>> ERROR in flush loop: {e}")

    def flush(self):
        current_time = int(time.time())
        current_bucket = (current_time // self.bucket_seconds) * self.bucket_seconds
        completed = {}

        with self._lock:
            for key, recs in list(self.buckets.items()):
                _, _, bucket_time = key
                if bucket_time < current_bucket:
                    completed[key] = recs
                    del self.buckets[key]

        total = 0
        for (table_name, schema_id, bucket_time), recs in completed.items():
            df = pd.DataFrame(recs)
            schema_meta = SCHEMA_AGG.get(schema_id, {})
            name = schema_meta.get("name", f"schema_{schema_id}_agg")
            group_by = schema_meta.get("group_by", [])
            agg_fields = schema_meta.get("agg_fields", [])

            for f in agg_fields:
                if f in df.columns:
                    df[f] = pd.to_numeric(df[f], errors="coerce")

            group_cols = group_by + ["_bucket_start_ns"]
            agg_dict = {f: ["count", "mean", "min", "max", "sum"] for f in agg_fields}

            grouped = df.groupby(group_cols).agg(agg_dict)
            grouped.columns = [f"{col}_{stat}" for col, stat in grouped.columns]
            grouped = grouped.reset_index()

            for _, row in grouped.iterrows():
                record = row.to_dict()
                record["bucket_start_ns"] = record.pop("_bucket_start_ns", None)
                record = {k: v for k, v in record.items() if v is not None and not (isinstance(v, float) and pd.isna(v))}
                print("🔥 LINE TO INFLUX:", record, " f " ,schema_id)
                self.db_writer.write(name, record, schema_id=schema_id)
                total += len(grouped)

        return total

    def stop(self):
        self._stop.set()
        self.flush()


# import time
# import threading
# import pandas as pd
# from collections import defaultdict
# from src.telemetry.schema_loader import SCHEMA_AGG

# class TelemetryAggregator:
#     def __init__(self, db_writer, flush_interval: int = 5, bucket_seconds: int = 60):
#         self.db_writer = db_writer
#         self.flush_interval = flush_interval
#         self.bucket_seconds = bucket_seconds
#         self.buckets = defaultdict(list)
#         self._stop = threading.Event()
#         self._lock = threading.Lock()

#         t = threading.Thread(target=self._loop, daemon=True)
#         t.start()
#         print(f"AGG>> Aggregator started with flush_interval={flush_interval}s, bucket_seconds={bucket_seconds}s")

#     def add_record(self, table_name: str, record: dict, schema_id: int):
#         ts_ns = record.get("timestamp_ns", int(time.time() * 1e9))
#         ts_s = ts_ns // 1_000_000_000
#         bucket_time = (ts_s // self.bucket_seconds) * self.bucket_seconds
#         key = (table_name, schema_id, bucket_time)

#         with self._lock:
#             record["_bucket_start_ns"] = int(bucket_time * 1_000_000_000)
#             self.buckets[key].append(record)
#         print(f"AGG>> Added record to {table_name}, schema_id={schema_id}, bucket={bucket_time}")

#     def _loop(self):
#         while not self._stop.is_set():
#             time.sleep(self.flush_interval)
#             try:
#                 flushed = self.flush()
#                 if flushed > 0:
#                     print(f"AGG>> Flushed {flushed} aggregated records")
#             except Exception as e:
#                 print(f"AGG>> ERROR in flush loop: {e}")

#     def flush(self):
#         current_time = int(time.time())
#         current_bucket = (current_time // self.bucket_seconds) * self.bucket_seconds
#         completed = {}

#         with self._lock:
#             for key, recs in list(self.buckets.items()):
#                 _, _, bucket_time = key
#                 if bucket_time <= current_bucket - self.bucket_seconds:
#                     completed[key] = recs
#                     del self.buckets[key]

#         total = 0
#         for (table_name, schema_id, bucket_time), recs in completed.items():
#             df = pd.DataFrame(recs)
#             schema_meta = SCHEMA_AGG.get(schema_id, {})
#             name = schema_meta.get("name", f"{table_name}_agg")
#             group_by = schema_meta.get("group_by", [])
#             agg_fields = schema_meta.get("agg_fields", [])

#             if df.empty:
#                 continue

#             for f in agg_fields:
#                 if f in df.columns:
#                     df[f] = pd.to_numeric(df[f], errors="coerce")

#             group_cols = group_by + ["_bucket_start_ns"]
#             if agg_fields:
#                 agg_dict = {f: ["count", "mean", "min", "max", "sum"] for f in agg_fields}
#                 grouped = df.groupby(group_cols).agg(agg_dict)
#                 grouped.columns = [f"{col}_{stat}" for col, stat in grouped.columns]
#                 grouped = grouped.reset_index()
#             else:
#                 grouped = df.copy()
#                 grouped["bucket_start_ns"] = grouped["_bucket_start_ns"]

#             for _, row in grouped.iterrows():
#                 record_out = row.to_dict()
#                 record_out["bucket_start_ns"] = record_out.pop("_bucket_start_ns", int(time.time() * 1e9))

#                 # Remove None and NaN values before writing
#                 record_out = {
#                     k: v
#                     for k, v in record_out.items()
#                     if v is not None and not (isinstance(v, float) and pd.isna(v))
#                 }

#                 self.db_writer.write(name, record_out, schema_id=schema_id)

#             print(f"AGG>> Flushed {len(grouped)} records for table {name}, bucket {bucket_time}")
#             total += len(grouped)

#         return total

#     def stop(self):
#         self._stop.set()
#         flushed = self.flush()
#         print(f"AGG>> Aggregator stopped, final flush sent {flushed} records")
