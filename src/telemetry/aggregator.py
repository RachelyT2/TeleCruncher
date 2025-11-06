import time
import threading
import pandas as pd
from collections import defaultdict
from src.telemetry.schema_loader import SCHEMA_AGG


class TelemetryAggregator:
    def __init__(self, db_writer, flush_interval: int = 60, bucket_seconds: int = 360):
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

    # def flush(self):
    #     # current_time = int(time.time())
    #     # current_bucket = (current_time // self.bucket_seconds) * self.bucket_seconds
    #     # completed = {}
    #     with self._lock:
    #         if not self.buckets:
    #             return 0 

    #     max_ts_ns = max(
    #         rec.get("timestamp_ns", 0)
    #         for recs in self.buckets.values()
    #         for rec in recs
    #     )

    #     current_bucket = (max_ts_ns // 1_000_000_000 // self.bucket_seconds) * self.bucket_seconds

    #     completed = {}
    #     with self._lock:
    #         for key, recs in list(self.buckets.items()):
    #             _, _, bucket_time = key
    #             if bucket_time < current_bucket:
    #                 completed[key] = recs
    #                 del self.buckets[key]

    #     total = 0
    #     for (table_name, schema_id, bucket_time), recs in completed.items():
    #         df = pd.DataFrame(recs)
    #         schema_meta = SCHEMA_AGG.get(schema_id, {})
    #         name = schema_meta.get("name", f"schema_{schema_id}_agg")
    #         group_by = schema_meta.get("group_by", [])
    #         agg_fields = schema_meta.get("agg_fields", [])

    #         for f in agg_fields:
    #             if f in df.columns:
    #                 df[f] = pd.to_numeric(df[f], errors="coerce")

    #         group_cols = group_by + ["_bucket_start_ns"]
    #         agg_dict = {f: ["count", "mean", "min", "max", "sum"] for f in agg_fields}

    #         grouped = df.groupby(group_cols).agg(agg_dict)
    #         grouped.columns = [f"{col}_{stat}" for col, stat in grouped.columns]
    #         grouped = grouped.reset_index()

    #         for _, row in grouped.iterrows():
    #             record = row.to_dict()
    #             record["bucket_start_ns"] = record.pop("_bucket_start_ns", None)
    #             record = {k: v for k, v in record.items() if v is not None and not (isinstance(v, float) and pd.isna(v))}
    #             self.db_writer.write(name, record, schema_id=schema_id)
    #             total += len(grouped)

    #     return total

    # def stop(self):
    #     self._stop.set()
    #     self.flush()

    def flush(self):
        with self._lock:
            if not self.buckets:
                return 0

            max_ts_ns = max(
                rec.get("timestamp_ns", 0)
                for recs in self.buckets.values()
                for rec in recs
            )

        current_bucket = (max_ts_ns // 1_000_000_000 // self.bucket_seconds) * self.bucket_seconds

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

            df["_bucket_start_ns"] = (df["timestamp_ns"] // 1_000_000_000 // self.bucket_seconds) * self.bucket_seconds * 1_000_000_000

            group_cols = group_by + ["_bucket_start_ns"]
            agg_dict = {f: ["count", "mean", "min", "max", "sum"] for f in agg_fields}

            grouped = df.groupby(group_cols).agg(agg_dict)
            grouped.columns = [f"{col}_{stat}" for col, stat in grouped.columns]
            grouped = grouped.reset_index()

            for _, row in grouped.iterrows():
                record = row.to_dict()
                record["bucket_start_ns"] = record.pop("_bucket_start_ns", None)
                record["telemetry_time_ns"] = int(row.get("timestamp_ns", bucket_time * 1_000_000_000))
                record["bucket_end_ns"] = int((bucket_time + self.bucket_seconds) * 1_000_000_000)

                record = {k: v for k, v in record.items() if v is not None and not (isinstance(v, float) and pd.isna(v))}

                self.db_writer.write(name, record, schema_id=schema_id)
                total += 1

        return total