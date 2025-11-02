import os
import sys
import time
from dotenv import load_dotenv
from influxdb_client_3 import InfluxDBClient3, Point

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.append(BASE_DIR)

ENV_PATH = os.path.join(BASE_DIR, "configs", ".env")
load_dotenv(dotenv_path=ENV_PATH)

class BaseInfluxWriter:
    def __init__(self):
        """Initialize InfluxDB client"""
        self.client = InfluxDBClient3(
            host=os.getenv("INFLUXDB_HOST", ""),
            token=os.getenv("INFLUXDB_TOKEN", ""),
            database=os.getenv("INFLUXDB_DATABASE", "")
        )

        # Single fixed tag
        self.fixed_tags = {"device_id": "FIXED01"}

    @staticmethod
    def generate_unique_records(num_records: int):
        """Generate records with fixed tag and changing value"""
        base_ns = time.time_ns()
        return [{
            "value": float(i),             # Changing value for each record
            "timestamp_ns": base_ns + i
        } for i in range(num_records)]

    def split_fields_tags(self, records):
        """Convert dict records -> Influx Points (Line Protocol ready)"""
        points = []
        for r in records:
            p = Point("perf_test")
            # Single fixed tag
            for k, v in self.fixed_tags.items():
                p.tag(k, str(v))
            # Changing field
            p.field("value", r["value"])
            # Timestamp
            p.time(r["timestamp_ns"], write_precision="ns")
            points.append(p)
        return points

    def send_records(self, points, **kwargs):
        """Abstract method - implemented by subclasses"""
        raise NotImplementedError("Subclasses must implement send_records")
