import json
from influxdb_client import InfluxDBClient, Point
import os
from dotenv import load_dotenv
from ingest_service.schema_mapper import SchemaMapper
from influxdb_client.client.write_api import SYNCHRONOUS
from utils.logging_config import setup_logging 

load_dotenv()
logger = setup_logging()

class InfluxWriter:
    """
    A writer class for InfluxDB.
    Handles point creation, schema-based tags/fields separation,
    and writing data into the database.
    """

    def __init__(self, schema_path: str = None):
        # Load InfluxDB configuration from environment variables
        self.url = os.getenv("INFLUXDB_URL", "http://localhost:8086")
        self.token = os.getenv("INFLUXDB_TOKEN", "my-token")
        self.org = os.getenv("INFLUXDB_ORG", "my-org")
        self.bucket = os.getenv("INFLUXDB_BUCKET", "telemetry")

        # Initialize InfluxDB client and writer
        self.client = InfluxDBClient(url=self.url, token=self.token, org=self.org)
        self.write_api = self.client.write_api(write_options=SYNCHRONOUS)

        # Load schema from file
        if schema_path is None:
            schema_path = os.path.join(os.path.dirname(__file__), "schema.json")

        with open(schema_path, "r") as f:
            self.schema = json.load(f)

    def write(self, measurement: str, data: dict):
        """
        Write a single measurement point to InfluxDB.
        Automatically separates tags and fields based on the schema.
        """
        if not isinstance(data, dict):
            logger.warning("Invalid data type, expected dict.")
            return

        # Split tags and fields based on schema
        tags, fields = SchemaMapper.split_tags_and_fields(data, self.schema)
        point = Point(measurement)

        # Add tags to the point
        for k, v in tags.items():
            point.tag(k, v)

        # Add fields to the point
        for k, v in fields.items():
            if v is not None:
                point.field(k, v)

        # Write the point to InfluxDB
        self.write_api.write(bucket=self.bucket, org=self.org, record=point)