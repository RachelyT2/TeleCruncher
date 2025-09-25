<<<<<<< HEAD
import os
import sys
import time
import random
from dotenv import load_dotenv
from influxdb_client_3 import Point, InfluxDBClient3


sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..","..")))
from src.utils.decorators import log_latency

# Load environment
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, "..", "..", "configs", ".env")
load_dotenv(dotenv_path=ENV_PATH)

# Initialize InfluxDB client
client = InfluxDBClient3(
    host=os.getenv("INFLUXDB_HOST", ""),
    token=os.getenv("INFLUXDB_TOKEN", ""),
    database=os.getenv("INFLUXDB_DATABASE", "")
)

def generate_unique_records(num_records: int):
    """Generate a list of unique telemetry points"""
    base_ns = time.time_ns()
    records = []
    for i in range(num_records):
        records.append({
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
            "scale_1eN": str(random.randint(-9, 9))})
    return records
def split_fields_tags(records):
    points = []
    for record in records:
        point = Point("tele")
        # Tags
        point.tag("device_id_ascii", str(record["device_id_ascii"]))
        point.tag("scope", str(record["scope"]))
        point.tag("gpu_index", str(record["gpu_index"]))
        point.tag("block_id", str(record["block_id"]))
        point.tag("thread_id", str(record["thread_id"]))
        point.tag("metric_id", str(record["metric_id"]))
        point.tag("unit_code", str(record["unit_code"]))
        # Fields
        point.field("schema_version", float(record["schema_version"]))
        point.field("value_bits", float(record["value_bits"]))
        point.field("scale_1eN", str(record["scale_1eN"]))
        # Timestamp
        point.time(record["timestamp_ns"], write_precision="ns")
        points.append(point)

    return points

@log_latency
def send_records(points, batch_size=50000):
    # Send in batches
    for i in range(0, len(points), batch_size):
        client.write(record=points[i:i+batch_size])

if __name__ == "__main__":
    NUM_RECORDS = 1000000
    telemetry_records = generate_unique_records(NUM_RECORDS)
    points = split_fields_tags(telemetry_records)
=======
import os
import sys
import time
import random
from dotenv import load_dotenv
from influxdb_client_3 import Point, InfluxDBClient3


sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..","..")))
from src.utils.decorators import log_latency

# Load environment
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, "..", "..", "configs", ".env")
load_dotenv(dotenv_path=ENV_PATH)

# Initialize InfluxDB client
client = InfluxDBClient3(
    host=os.getenv("INFLUXDB_HOST", ""),
    token=os.getenv("INFLUXDB_TOKEN", ""),
    database=os.getenv("INFLUXDB_DATABASE", "")
)

def generate_unique_records(num_records: int):
    """Generate a list of unique telemetry points"""
    base_ns = time.time_ns()
    records = []
    for i in range(num_records):
        records.append({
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
            "scale_1eN": str(random.randint(-9, 9))})
    return records
def split_fields_tags(records):
    points = []
    for record in records:
        point = Point("tele")
        # Tags
        point.tag("device_id_ascii", str(record["device_id_ascii"]))
        point.tag("scope", str(record["scope"]))
        point.tag("gpu_index", str(record["gpu_index"]))
        point.tag("block_id", str(record["block_id"]))
        point.tag("thread_id", str(record["thread_id"]))
        point.tag("metric_id", str(record["metric_id"]))
        point.tag("unit_code", str(record["unit_code"]))
        # Fields
        point.field("schema_version", float(record["schema_version"]))
        point.field("value_bits", float(record["value_bits"]))
        point.field("scale_1eN", str(record["scale_1eN"]))
        # Timestamp
        point.time(record["timestamp_ns"], write_precision="ns")
        points.append(point)

    return points

@log_latency
def send_records(points, batch_size=50000):
    # Send in batches
    for i in range(0, len(points), batch_size):
        client.write(record=points[i:i+batch_size])

if __name__ == "__main__":
    NUM_RECORDS = 1000000
    telemetry_records = generate_unique_records(NUM_RECORDS)
    points = split_fields_tags(telemetry_records)
>>>>>>> 86874c709507d7cbd01957bdf949cf8a8497a568
    send_records(points)