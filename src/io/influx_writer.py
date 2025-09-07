### 2.7 first

# # import json
# # from influxdb_client import InfluxDBClient, Point
# # import os
# # import sys
# # sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
# # from dotenv import load_dotenv
# # from src.telemetry.Split_tags_and_fields import Split_tags_and_fields
# # from influxdb_client.client.write_api import SYNCHRONOUS
# # from utils.logging_config import setup_logging

# # BASE_DIR = os.path.dirname(os.path.abspath(__file__)) 
# # ENV_PATH = os.path.join(BASE_DIR, "..", "..", "configs", ".env")
# # ENV_PATH = os.path.normpath(ENV_PATH)
# # load_dotenv(dotenv_path=ENV_PATH)

# # logger = setup_logging()

# # class InfluxWriter:
# #     """
# #     A writer class for InfluxDB.
# #     Handles point creation, schema-based tags/fields separation,
# #     and writing data into the database.
# #     """

# #     def __init__(self, schema_path: str = None):
# #         self.url = os.getenv("INFLUXDB_URL", "")
# #         self.token = os.getenv("INFLUXDB_TOKEN", "my-token")
# #         self.org = os.getenv("INFLUXDB_ORG", "my-org")
# #         self.bucket = os.getenv("INFLUXDB_BUCKET", "telemetry")

# #         self.client = InfluxDBClient(url=self.url, token=self.token, org=self.org)
# #         self.write_api = self.client.write_api(write_options=SYNCHRONOUS)

# #         if schema_path is None:
# #             base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
# #             schema_path = os.path.join(base_dir, "src", "schemas", "telemetry.schema.json")

# #         logger.info(f"Loading schema from: {schema_path}")

# #         try:
# #             with open(schema_path, "r") as f:
# #                 self.schema = json.load(f)
# #         except FileNotFoundError:
# #             logger.error(f"Schema file not found at {schema_path}")
# #             raise

# #     def write(self, measurement: str, data: dict):
# #         """
# #         Write a single measurement point to InfluxDB.
# #         Automatically separates tags and fields based on the schema.
# #         """
# #         if not isinstance(data, dict):
# #             logger.warning("Invalid data type, expected dict.")
# #             return

# #         # Split tags and fields based on schema
# #         tags, fields = Split_tags_and_fields.split_tags_and_fields(data, self.schema)
# #         point = Point(measurement)

# #         for k, v in tags.items():
# #             point.tag(k, v)

# #         for k, v in fields.items():
# #             if v is not None:
# #                 point.field(k, v)

# #         try:
# #             self.write_api.write(bucket=self.bucket, org=self.org, record=point)
# #             logger.debug(f"Point written to InfluxDB: {point.to_line_protocol()}")
# #         except Exception as e:
# #             logger.error(f"Failed to write point to InfluxDB: {e}")


### 2.7 improve

# import json
# from influxdb_client import InfluxDBClient, Point
# import os
# import sys
# from time import sleep
# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
# from dotenv import load_dotenv
# from src.telemetry.Split_tags_and_fields import Split_tags_and_fields
# from influxdb_client.client.write_api import SYNCHRONOUS
# from utils.logging_config import setup_logging

# BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# ENV_PATH = os.path.join(BASE_DIR, "..", "..", "configs", ".env")
# ENV_PATH = os.path.normpath(ENV_PATH)
# load_dotenv(dotenv_path=ENV_PATH)

# logger = setup_logging()

# class InfluxWriter:
#     """
#     Improved writer for InfluxDB 2.7-style client.
#     Adds batching and retry for faster writes.
#     """

#     def __init__(self, schema_path: str = None, batch_size: int = 100, max_retries: int = 3):
#         self.url = os.getenv("INFLUXDB_URL", "")
#         self.token = os.getenv("INFLUXDB_TOKEN", "my-token")
#         self.org = os.getenv("INFLUXDB_ORG", "my-org")
#         self.bucket = os.getenv("INFLUXDB_BUCKET", "telemetry")
#         self.batch_size = batch_size
#         self.max_retries = max_retries

#         self.client = InfluxDBClient(url=self.url, token=self.token, org=self.org)
#         self.write_api = self.client.write_api(write_options=SYNCHRONOUS)

#         if schema_path is None:
#             base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
#             schema_path = os.path.join(base_dir, "src", "schemas", "telemetry.schema.json")

#         logger.info(f"Loading schema from: {schema_path}")
#         try:
#             with open(schema_path, "r") as f:
#                 self.schema = json.load(f)
#         except FileNotFoundError:
#             logger.error(f"Schema file not found at {schema_path}")
#             raise

#         # Internal buffer for batching
#         self._buffer = []

#     def write(self, measurement: str, data: dict):
#         """
#         Queue a single point for writing. Flushes automatically when batch_size is reached.
#         """
#         if not isinstance(data, dict):
#             logger.warning("Invalid data type, expected dict.")
#             return

#         tags, fields = Split_tags_and_fields.split_tags_and_fields(data, self.schema)
#         point = Point(measurement)
#         for k, v in tags.items():
#             point.tag(k, v)
#         for k, v in fields.items():
#             if v is not None:
#                 point.field(k, v)

#         self._buffer.append(point)

#         if len(self._buffer) >= self.batch_size:
#             self._flush()

#     def _flush(self):
#         """
#         Flush the buffer to InfluxDB with retry.
#         """
#         for attempt in range(1, self.max_retries + 1):
#             try:
#                 self.write_api.write(bucket=self.bucket, org=self.org, record=self._buffer)
#                 logger.debug(f"Batch written: {len(self._buffer)} points")
#                 self._buffer.clear()
#                 return
#             except Exception as e:
#                 logger.warning(f"Write attempt {attempt} failed: {e}")
#                 sleep(0.1 * attempt)
#         logger.error(f"Failed to write batch after {self.max_retries} attempts")
#         self._buffer.clear()

#     def flush_remaining(self):
#         """
#         Flush any remaining points in the buffer.
#         """
#         if self._buffer:
#             self._flush()

### 3 better
import json
import os
import sys
from time import sleep
from dotenv import load_dotenv

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from influxdb_client_3 import InfluxDBClient3, Point
from utils.logging_config import setup_logging
from src.telemetry.Split_tags_and_fields import Split_tags_and_fields

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, "..", "..", "configs", ".env")
ENV_PATH = os.path.normpath(ENV_PATH)
load_dotenv(dotenv_path=ENV_PATH)

logger = setup_logging()

class InfluxWriter:
    """
    High-performance writer for InfluxDB 3.
    Uses batching, retries, and efficient point creation.
    """

    def __init__(self, schema_path=None, batch_size=500, max_retries=3):
        self.host = os.getenv("INFLUXDB_HOST", "http://localhost:8086")
        self.token = os.getenv("INFLUXDB_TOKEN", "")
        self.database = os.getenv("INFLUXDB_DATABASE", "telemetry")
        self.batch_size = batch_size
        self.max_retries = max_retries

        # Initialize client
        self.client = InfluxDBClient3(
            host=self.host,
            token=self.token,
            database=self.database,
        )

        # Load schema
        if schema_path is None:
            schema_path = os.path.join(BASE_DIR, "..", "schemas", "telemetry.schema.json")
        schema_path = os.path.normpath(schema_path)

        if not os.path.exists(schema_path):
            logger.error(f"Schema file not found: {schema_path}")
            raise FileNotFoundError(schema_path)

        logger.info(f"Using schema path: {schema_path}")
        with open(schema_path, "r") as f:
            self.schema = json.load(f)

        # Internal buffer for batching
        self._buffer = []

    def write(self, measurement: str, data: dict):
        """
        Add a point to the buffer and flush if batch is full.
        """
        if not isinstance(data, dict):
            logger.warning("Invalid data type, expected dict.")
            return

        tags, fields = Split_tags_and_fields.split_tags_and_fields(data, self.schema)
        point = Point(measurement)
        for k, v in tags.items():
            point.tag(k, v)
        for k, v in fields.items():
            if v is not None:
                point.field(k, v)

        self._buffer.append(point)

        if len(self._buffer) >= self.batch_size:
            self._flush()

    def _flush(self):
        """
        Flush current buffer with retries.
        """
        if not self._buffer:
            return

        for attempt in range(1, self.max_retries + 1):
            try:
                # Write batch to InfluxDB
                self.client.write(record=self._buffer)
                logger.debug(f"Batch written: {len(self._buffer)} points")
                self._buffer.clear()
                return
            except Exception as e:
                logger.warning(f"Write attempt {attempt} failed: {e}")
                sleep(0.1 * attempt)

        logger.error(f"Failed to write batch after {self.max_retries} retries.")
        self._buffer.clear()

    def flush_remaining(self):
        """
        Flush any remaining points in the buffer.
        """
        self._flush()
