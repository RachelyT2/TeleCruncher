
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
        Add a point to the buffer and flush if batch is full OR if few records only.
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

        # Flush if reached batch size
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
                self.client.write(record=self._buffer)
                logger.info(f"✅ Wrote {len(self._buffer)} points to InfluxDB")
                self._buffer.clear()
                return
            except Exception as e:
                logger.warning(f"Write attempt {attempt} failed: {e}")
                sleep(0.1 * attempt)

        logger.error(f"❌ Failed to write batch after {self.max_retries} retries.")
        self._buffer.clear()

    def flush_remaining(self):
        """
        Flush any remaining points in the buffer.
        """
        if self._buffer:
            logger.info(f"🔄 Flushing remaining {len(self._buffer)} points to InfluxDB")
            self._flush()