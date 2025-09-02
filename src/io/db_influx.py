import json
from influxdb_client import InfluxDBClient, Point
import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from dotenv import load_dotenv
from src.telemetry.Split_tags_and_fields import Split_tags_and_fields
from influxdb_client.client.write_api import SYNCHRONOUS
from utils.logging_config import setup_logging

BASE_DIR = os.path.dirname(os.path.abspath(__file__)) 
ENV_PATH = os.path.join(BASE_DIR, "..", "..", "configs", ".env")
ENV_PATH = os.path.normpath(ENV_PATH)
load_dotenv(dotenv_path=ENV_PATH)

logger = setup_logging()

class InfluxWriter:
    """
    A writer class for InfluxDB.
    Handles point creation, schema-based tags/fields separation,
    and writing data into the database.
    """

    def __init__(self, schema_path: str = None):
        # Load InfluxDB configuration from environment variables
        self.url = os.getenv("INFLUXDB_URL", "")
        self.token = os.getenv("INFLUXDB_TOKEN", "my-token")
        self.org = os.getenv("INFLUXDB_ORG", "my-org")
        self.bucket = os.getenv("INFLUXDB_BUCKET", "telemetry")

        # Initialize InfluxDB client and writer
        self.client = InfluxDBClient(url=self.url, token=self.token, org=self.org)
        self.write_api = self.client.write_api(write_options=SYNCHRONOUS)

        # Resolve schema path
        if schema_path is None:
            # Get the absolute path to the root of the project
            base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
            schema_path = os.path.join(base_dir, "src", "schemas", "telemetry.schema.json")

        # Log schema path for debugging
        logger.info(f"Loading schema from: {schema_path}")

        # Load the schema JSON file
        try:
            with open(schema_path, "r") as f:
                self.schema = json.load(f)
        except FileNotFoundError:
            logger.error(f"Schema file not found at {schema_path}")
            raise

    def write(self, measurement: str, data: dict):
        """
        Write a single measurement point to InfluxDB.
        Automatically separates tags and fields based on the schema.
        """
        if not isinstance(data, dict):
            logger.warning("Invalid data type, expected dict.")
            return

        # Split tags and fields based on schema
        tags, fields = Split_tags_and_fields.split_tags_and_fields(data, self.schema)
        point = Point(measurement)

        # Add tags to the point
        for k, v in tags.items():
            point.tag(k, v)

        # Add fields to the point
        for k, v in fields.items():
            if v is not None:
                point.field(k, v)

        # Write the point to InfluxDB
        try:
            self.write_api.write(bucket=self.bucket, org=self.org, record=point)
            logger.debug(f"Point written to InfluxDB: {point.to_line_protocol()}")
        except Exception as e:
            logger.error(f"Failed to write point to InfluxDB: {e}")
