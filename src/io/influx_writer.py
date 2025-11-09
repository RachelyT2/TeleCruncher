# import os
# import sys
# import json
# import threading
# from time import sleep, time_ns
# from dotenv import load_dotenv
# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
# from src.telemetry.schema_loader import SCHEMA_METADATA
# from src.utils.decorators import log_latency
# from influxdb_client_3 import InfluxDBClient3
# from src.utils.logging_config import setup_logging
# from src.telemetry.Split_tags_and_fields import SplitTagsAndFields

# BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# ENV_PATH = os.path.join(BASE_DIR, "..", "..", "configs", ".env")
# ENV_PATH = os.path.normpath(ENV_PATH)
# load_dotenv(dotenv_path=ENV_PATH)

# logger = setup_logging()

# class InfluxWriterLP:
#     def __init__(self, schema_path=None, batch_size=10000, max_retries=3, flush_interval_sec=2):
#         self.host = os.getenv("INFLUXDB_HOST", "")
#         self.token = os.getenv("INFLUXDB_TOKEN", "")
#         self.database = os.getenv("INFLUXDB_DATABASE", "")

#         self.batch_size = batch_size
#         self.max_retries = max_retries
#         self.flush_interval_sec = flush_interval_sec

#         self.db = self._init_db()
#         self.schema = self._load_schema(schema_path)
#         self._buffer = []
#         self._lock = threading.Lock()
#         self._last_flush = time_ns() / 1e9  # seconds

#         # start background flush thread
#         self._stop_event = threading.Event()
#         self._thread = threading.Thread(target=self._flush_worker, daemon=True)
#         self._thread.start()

#     def _init_db(self):
#         return InfluxDBClient3(host=self.host, token=self.token, database=self.database)

#     def _load_schema(self, schema_path):
#         if schema_path is None:
#             schema_path = os.path.join(BASE_DIR, "..", "schemas", "schema", "telemetry.schema.json")
#         schema_path = os.path.normpath(schema_path)

#         if not os.path.exists(schema_path):
#             logger.error(f"Schema file not found: {schema_path}")
#             raise FileNotFoundError(schema_path)

#         with open(schema_path, "r") as f:
#             return json.load(f)

#     @log_latency
#     def write(self, measurement: str, data: dict, schema_id: int = None):
#         if not isinstance(data, dict):
#             logger.warning("Invalid data type, expected dict.")
#             return

#         schema_meta = None
#         if schema_id is not None:
#             schema_meta = SCHEMA_METADATA.get(schema_id)
#             if schema_meta is None:
#                 logger.debug(f"No SCHEMA_METADATA found for schema_id={schema_id}; falling back to schema-based classification.")

#         tags, fields, timestamp = SplitTagsAndFields.split_tags_and_fields(data, self.schema, schema_meta)
#         lp_line = self._build_lp_line(measurement, tags, fields, timestamp)

#         with self._lock:
#             self._buffer.append(lp_line)
#             if len(self._buffer) >= self.batch_size:
#                 self._flush_buffer()

#     def _escape_key(self, s: str) -> str:
#         return str(s).replace(" ", "\\ ").replace(",", "\\,").replace("=", "\\=")

#     def _build_lp_line(self, measurement, tags, fields, timestamp):
#         meas = self._escape_key(measurement)
#         tag_str = ",".join([f"{self._escape_key(k)}={self._escape_key(v)}" for k, v in sorted(tags.items())])

#         field_parts = []
#         for k, v in fields.items():
#             k_esc = self._escape_key(k)
#             if isinstance(v, str):
#                 field_parts.append(f'{k_esc}="{v}"')
#             elif isinstance(v, bool):
#                 field_parts.append(f"{k_esc}={str(v).lower()}")
#             elif isinstance(v, int):
#                 field_parts.append(f"{k_esc}={v}i")
#             else:
#                 field_parts.append(f"{k_esc}={v}")
#         field_str = ",".join(field_parts)

#         ts = timestamp if timestamp else time_ns()
#         return f"{meas},{tag_str} {field_str} {ts}" if tag_str else f"{meas} {field_str} {ts}"

#     def _flush_buffer(self):
#         buffer_copy = self._buffer.copy()
#         self._buffer.clear()
#         threading.Thread(target=self._write_buffer_to_db, args=(buffer_copy,), daemon=True).start()
#         self._last_flush = time_ns() / 1e9

#     # @log_latency
#     def _write_buffer_to_db(self, buffer_lines):
#         if not buffer_lines:
#             return

#         payload = "\n".join(buffer_lines) + "\n"
#         for attempt in range(1, self.max_retries + 1):
#             try:
#                 self._only_write_buffer_to_db(payload)
#                 # self.db.write(record=payload, no_sync=True)
#                 logger.info(f"Wrote {len(payload.splitlines())} points to InfluxDB in {self._only_write_buffer_to_db.last_latency:.2f} ms; start={self._only_write_buffer_to_db.last_start_time}")
#                 return
#             except Exception as e:
#                 logger.warning(f"Write attempt {attempt} failed: {e}")
#                 sleep(0.1 * attempt)

#         logger.error(f"❌ Failed to write batch after {self.max_retries} retries.")

#     def _flush_worker(self):
#         """Background thread that flushes buffer every flush_interval_sec seconds"""
#         while not self._stop_event.is_set():
#             sleep(self.flush_interval_sec)
#             with self._lock:
#                 if self._buffer:
#                     self._flush_buffer()

#     def flush_remaining(self):
#         with self._lock:
#             if self._buffer:
#                 self._flush_buffer()

#     def stop(self):
#         self._stop_event.set()
#         self._thread.join()
#         self.flush_remaining()


#     @log_latency
#     def _only_write_buffer_to_db(self, buffer):
#         self.db.write(record=buffer, no_sync=True)
#2

import os
import sys
import json
import threading
import re
from time import sleep, time_ns
from typing import Dict, List, Any, Optional
from dotenv import load_dotenv

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from src.telemetry.schema_loader import SCHEMA_METADATA
from src.utils.decorators import log_latency
from influxdb_client_3 import InfluxDBClient3
# from src.utils.logging_config import setup_logging
from src.telemetry.Split_tags_and_fields import SplitTagsAndFields
from src.telemetry.schema_loader import COMPOSITE_TAG_FIELDS 

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.normpath(os.path.join(BASE_DIR, "..", "..", "configs", ".env"))
load_dotenv(dotenv_path=ENV_PATH)

logger = logging.getLogger()


class InfluxWriterLP:
    """
    Writer optimized for high-throughput telemetry ingestion into InfluxDB,
    using Line Protocol batching and async flush.
    """

    def __init__(self, schema_path=None, batch_size=10000, max_retries=3, flush_interval_sec=2):
        self.host = os.getenv("INFLUXDB_HOST", "")
        self.token = os.getenv("INFLUXDB_TOKEN", "")
        self.database = os.getenv("INFLUXDB_DATABASE", "")

        if not all([self.host, self.token, self.database]):
            raise EnvironmentError("❌ Missing InfluxDB connection environment variables")

        self.batch_size = batch_size
        self.max_retries = max_retries
        self.flush_interval_sec = flush_interval_sec

        self.db = self._init_db()
        self.schema = self._load_schema(schema_path)
        self._buffer = []
        self._lock = threading.Lock()
        self._last_flush = time_ns() / 1e9 

        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._flush_worker, daemon=True)
        self._thread.start()

        logger.info(f"InfluxWriterLP initialized ✅ host={self.host}, db={self.database}")

    def _init_db(self):
        return InfluxDBClient3(host=self.host, token=self.token, database=self.database)

    def _load_schema(self, schema_path):
        if schema_path is None:
            schema_path = os.path.normpath(os.path.join(BASE_DIR, "..", "schemas", "schema", "telemetry.schema.json"))

        if not os.path.exists(schema_path):
            logger.error(f"Schema file not found: {schema_path}")
            raise FileNotFoundError(schema_path)

        with open(schema_path, "r") as f:
            return json.load(f)

    @log_latency
    def write(self, measurement: str, data: dict, schema_id: int = None):
        """Add a single telemetry point to the write buffer."""
        if not isinstance(data, dict):
            logger.warning("Invalid data type, expected dict.")
            return

        schema_meta = SCHEMA_METADATA.get(schema_id) if schema_id else None
        tags, fields, timestamp = SplitTagsAndFields.split_tags_and_fields(
            data, self.schema, schema_meta
        )
        timestamp = int(data.get("timestamp_ns") or data.get("telemetry_time_ns") or time_ns())
        #timestamp = int(timestamp or time_ns())

        if schema_id in COMPOSITE_TAG_FIELDS:
            tag_fields = COMPOSITE_TAG_FIELDS[schema_id]
            composite_values = [
                str(tags.get(field, "None")) if tags.get(field) is not None else "None"
                for field in tag_fields
            ]
            composite_tag_value = "-".join(composite_values)
            tags["composite_tag"] = composite_tag_value

        lp_line = self._build_lp_line(measurement, tags, fields, timestamp)

        with self._lock:
            self._buffer.append(lp_line)
            if len(self._buffer) >= self.batch_size:
                self._flush_buffer()

    def write_batch(
        self,
        measurement: str,
        records: List[Dict[str, Any]],
        schema_ids: Optional[List[int]] = None,
    ) -> int:
        """
        Write multiple records efficiently in one operation.
        
        Example:
            records = [{"temp": 20}, {"temp": 21}, {"temp": 22}]
            schema_ids = [1, 1, 1]
            writer.write_batch("temperature", records, schema_ids)
        """
        if not records:
            return 0

        lines = []
        for i, data in enumerate(records):
            if not isinstance(data, dict):
                continue

            schema_id = schema_ids[i] if schema_ids and i < len(schema_ids) else None
            schema_meta = SCHEMA_METADATA.get(schema_id) if schema_id else None

            try:
                tags, fields, timestamp = SplitTagsAndFields.split_tags_and_fields(
                    data, self.schema, schema_meta
                )
                lp_line = self._build_lp_line(measurement, tags, fields, timestamp)
                lines.append(lp_line)
            except Exception as e:
                logger.error(f"Failed to format record {i}: {e}")
                continue

        if not lines:
            return 0

        # הוסף לbuffer (יעשה auto-flush אם צריך)
        with self._lock:
            self._buffer.extend(lines)
            if len(self._buffer) >= self.batch_size:
                self._flush_buffer()

        return len(lines)


    def write_batch_multi_measurement(
        self,
        records_by_measurement: Dict[str, List[Dict[str, Any]]],
        schema_ids_by_measurement: Optional[Dict[str, List[int]]] = None,
    ) -> Dict[str, int]:
        """
        Write batches for multiple measurements efficiently.
        
        Example:
            records_by_table = {
                "temperature": [{"temp": 20}, {"temp": 21}],
                "pressure": [{"press": 1013}],
            }
            schema_ids_by_table = {
                "temperature": [1, 1],
                "pressure": [2],
            }
            writer.write_batch_multi_measurement(records_by_table, schema_ids_by_table)
        """
        results = {}
        total_lines = []

        for measurement, records in records_by_measurement.items():
            if not records:
                continue

            schema_ids = (
                schema_ids_by_measurement.get(measurement)
                if schema_ids_by_measurement
                else None
            )

            for i, data in enumerate(records):
                if not isinstance(data, dict):
                    continue

                schema_id = schema_ids[i] if schema_ids and i < len(schema_ids) else None
                schema_meta = SCHEMA_METADATA.get(schema_id) if schema_id else None

                try:
                    tags, fields, timestamp = SplitTagsAndFields.split_tags_and_fields(
                        data, self.schema, schema_meta
                    )
                    lp_line = self._build_lp_line(measurement, tags, fields, timestamp)
                    total_lines.append(lp_line)
                except Exception as e:
                    logger.error(f"Failed to format record for {measurement}: {e}")
                    continue

            results[measurement] = len([r for r in records])

        if not total_lines:
            return {}

        # הוסף את כל השורות לbuffer
        with self._lock:
            self._buffer.extend(total_lines)
            if len(self._buffer) >= self.batch_size:
                self._flush_buffer()

        logger.info(f"✅ Buffered {len(total_lines)} records across {len(results)} measurements")
        return results
    def _escape_key(self, s: str) -> str:
        return str(s).replace(" ", "\\ ").replace(",", "\\,").replace("=", "\\=")

    def _build_lp_line(self, measurement, tags, fields, timestamp):
        meas = self._escape_key(measurement)
        tag_str = ",".join(f"{self._escape_key(k)}={self._escape_key(v)}" for k, v in sorted(tags.items()))

        field_parts = []
        for k, v in fields.items():
            k_esc = self._escape_key(k)
            if isinstance(v, str):
                field_parts.append(f'{k_esc}="{v}"')
            elif isinstance(v, bool):
                field_parts.append(f"{k_esc}={str(v).lower()}")
            elif isinstance(v, int):
                field_parts.append(f"{k_esc}={v}i")
            elif isinstance(v, (float, complex)):
                field_parts.append(f"{k_esc}={v}")
        field_str = ",".join(field_parts)

        return f"{meas},{tag_str} {field_str} {timestamp}" if tag_str else f"{meas} {field_str} {timestamp}"

    def _flush_buffer(self):
        if not self._buffer:
            return

        buffer_copy = self._buffer.copy()
        self._buffer.clear()

        threading.Thread(target=self._write_buffer_to_db, args=(buffer_copy,), daemon=True).start()
        self._last_flush = time_ns() / 1e9

    def _write_buffer_to_db(self, buffer_lines):
        """Send a full batch to InfluxDB."""
        if not buffer_lines:
            return

        payload = "\n".join(buffer_lines).strip() + "\n"

        sanitized = re.sub(r"\sNone(?=\n|$)", "", payload)

        for attempt in range(1, self.max_retries + 1):
            try:
                self._only_write_buffer_to_db(sanitized)
                logger.info(
                    f"✅ Wrote {len(buffer_lines)} points to InfluxDB "
                    f"in {self._only_write_buffer_to_db.last_latency:.2f} ms"
                )
                return
            except Exception as e:
                logger.warning(f"⚠️ Write attempt {attempt} failed: {e}")
                sleep(0.2 * attempt)

        logger.error(f"❌ Failed to write batch after {self.max_retries} retries.")

    def _flush_worker(self):
        """Periodic background flush worker."""
        while not self._stop_event.is_set():
            sleep(self.flush_interval_sec)
            with self._lock:
                if self._buffer:
                    self._flush_buffer()

    def flush_remaining(self):
        with self._lock:
            if self._buffer:
                self._flush_buffer()

    def stop(self):
        """Stop background thread and flush remaining data."""
        self._stop_event.set()
        self._thread.join(timeout=2)
        self.flush_remaining()

    @log_latency
    def _only_write_buffer_to_db(self, buffer):
        """Actually write to InfluxDB (clean payload, no None or schema_id)."""
        if not buffer or not isinstance(buffer, str):
            logger.warning("Skipping empty or invalid buffer write.")
            return
        self.db.write(record=buffer, no_sync=True, write_precision="ns")
