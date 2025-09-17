import os
import sys
import time
import random
from dotenv import load_dotenv
from influxdb_client_3 import Point, InfluxDBClient3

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

    @staticmethod
    def generate_unique_records(num_records: int):
        """Generate fake telemetry records"""
        base_ns = time.time_ns()
        return [{
            "schema_version": 1,
            "device_id_ascii": ''.join(random.choices("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", k=8)),
            "gpu_index": random.randint(0, 15),
            "timestamp_ns": base_ns + i,
            "scope": random.choice(["DEVICE", "BLOCK", "THREAD"]),
            "block_id": random.randint(0, 65534),
            "thread_id": random.randint(0, 1023),
            "metric_id": random.randint(0, 2000),
            "value_bits": random.randint(0, 100000),
            "unit_code": random.randint(0, 255),
            "scale_1eN": str(random.randint(-9, 9))
        } for i in range(num_records)]

    @staticmethod
    def split_fields_tags(records):
        """Convert dict records -> Influx Points"""
        points = []
        for r in records:
            p = Point("tele")
            # Tags
            for k in ["device_id_ascii", "scope", "gpu_index", "block_id",
                      "thread_id", "metric_id", "unit_code"]:
                p.tag(k, str(r[k]))
            # Fields
            p.field("schema_version", float(r["schema_version"]))
            p.field("value_bits", float(r["value_bits"]))
            p.field("scale_1eN", str(r["scale_1eN"]))
            # Timestamp
            p.time(r["timestamp_ns"], write_precision="ns")
            points.append(p)
        return points

    def send_records(self, points, **kwargs):
        """Abstract method - implemented by subclasses"""
        raise NotImplementedError("Subclasses must implement send_records")
