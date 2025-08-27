import json
import logging
from influxdb_client import InfluxDBClient, Point
import os
from dotenv import load_dotenv
from ingest_service.schema_mapper import SchemaMapper
from influxdb_client.client.write_api import SYNCHRONOUS

load_dotenv()

# הגדרת לוגים בסיסית
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class InfluxWriter:
    def __init__(self, schema_path: str = None):
        self.url = os.getenv("INFLUXDB_URL", "http://localhost:8086")
        self.token = os.getenv("INFLUXDB_TOKEN", "my-token")
        self.org = os.getenv("INFLUXDB_ORG", "my-org")
        self.bucket = os.getenv("INFLUXDB_BUCKET", "telemetry")

        self.client = InfluxDBClient(url=self.url, token=self.token, org=self.org)
        self.write_api = self.client.write_api(write_options=SYNCHRONOUS)

        if schema_path is None:
            schema_path = os.path.join(os.path.dirname(__file__), "schema.json")

        with open(schema_path, "r") as f:
            self.schema = json.load(f)

    def write(self, measurement: str, data: dict):
        # מפצלים את הנתונים לפי הסכמה
        tags, fields = SchemaMapper.split_tags_and_fields(data, self.schema)

        # בניית ה-Point
        point = Point(measurement)
        for k, v in tags.items():
            point = point.tag(k, v)
        for k, v in fields.items():
            point = point.field(k, v)

        # כתיבה ל-InfluxDB
        self.write_api.write(bucket=self.bucket, org=self.org, record=point)
        
        # לוג אחרי הכתיבה
        logger.info("✅ Successfully written to InfluxDB")
