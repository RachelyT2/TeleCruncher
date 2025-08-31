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

    def write(self, measurement: str, data):

        tags, fields = SchemaMapper.split_tags_and_fields(data, self.schema)

        point = Point(measurement)

        # add tags
        for k, v in tags.items():
            if v is not None:
                point = point.tag(k, str(v))

        # add fields
        for k, v in fields.items():
            if v is None:
                continue

            if k == "value":
                if isinstance(v, bool):
                    point = point.field(k, 1.0 if v else 0.0)
                elif isinstance(v, int):
                    point = point.field(k, float(v))
                elif isinstance(v, float):
                    point = point.field(k, v)
                else:
                    point = point.field(k, str(v))
            elif k == "value_bits":
                point = point.field(k, str(v))
            elif k == "value_parsed":
                if isinstance(v, bool):
                    point = point.field(k, 1.0 if v else 0.0)
                elif isinstance(v, int):
                    point = point.field(k, float(v))
                elif isinstance(v, float):
                    point = point.field(k, v)
                else:
                    point = point.field(k, str(v))
            elif isinstance(v, bool):
                point = point.field(k, v)
            elif isinstance(v, int):
                point = point.field(k, float(v))
            elif isinstance(v, float):
                point = point.field(k, v)
            else:
                point = point.field(k, str(v))

        self.write_api.write(bucket=self.bucket, org=self.org, record=point)
