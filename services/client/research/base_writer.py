# # import os
# # import sys
# # import time
# # import random
# # from dotenv import load_dotenv
# # from influxdb_client_3 import Point, InfluxDBClient3

# # BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
# # sys.path.append(BASE_DIR)

# # ENV_PATH = os.path.join(BASE_DIR, "configs", ".env")
# # load_dotenv(dotenv_path=ENV_PATH)

# # class BaseInfluxWriter:
# #     def __init__(self):
# #         """Initialize InfluxDB client"""
# #         self.client = InfluxDBClient3(
# #             host=os.getenv("INFLUXDB_HOST", ""),
# #             token=os.getenv("INFLUXDB_TOKEN", ""),
# #             database=os.getenv("INFLUXDB_DATABASE", "")
# #         )

# #         # הגדרת Tags קבועים
# #         self.fixed_tags = {
# #             "device_id_ascii": "DEVICE01",
# #             "scope": "DEVICE",
# #             "gpu_index": "0",
# #             "block_id": "0",
# #             "thread_id": "0",
# #             "metric_id": "0",
# #             "unit_code": "1"
# #         }

# #     @staticmethod
# #     def generate_unique_records(num_records: int):
# #         """Generate fake telemetry records (Values vary, Tags fixed later)"""
# #         base_ns = time.time_ns()
# #         return [{
# #             "schema_version": 1,
# #             "value_bits": random.randint(0, 100000),
# #             "scale_1eN": str(random.randint(-9, 9)),
# #             "timestamp_ns": base_ns + i
# #         } for i in range(num_records)]

# #     def split_fields_tags(self, records):
# #         """Convert dict records -> Influx Points with fixed Tags"""
# #         points = []
# #         for r in records:
# #             p = Point("try")
# #             # Tags (קבועים)
# #             for k, v in self.fixed_tags.items():
# #                 p.tag(k, str(v))
# #             # Fields (רנדומליים)
# #             p.field("schema_version", float(r["schema_version"]))
# #             p.field("value_bits", float(r["value_bits"]))
# #             p.field("scale_1eN", str(r["scale_1eN"]))
# #             # Timestamp
# #             p.time(r["timestamp_ns"], write_precision="ns")
# #             points.append(p)
# #         return points

# #     def send_records(self, points, **kwargs):
# #         """Abstract method - implemented by subclasses"""
# #         raise NotImplementedError("Subclasses must implement send_records")

# import os
# import sys
# import time
# from dotenv import load_dotenv
# from influxdb_client_3 import Point, InfluxDBClient3

# BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
# sys.path.append(BASE_DIR)

# ENV_PATH = os.path.join(BASE_DIR, "configs", ".env")
# load_dotenv(dotenv_path=ENV_PATH)

# class BaseInfluxWriter:
#     def __init__(self):
#         """Initialize InfluxDB client"""
#         self.client = InfluxDBClient3(
#             host=os.getenv("INFLUXDB_HOST", ""),
#             token=os.getenv("INFLUXDB_TOKEN", ""),
#             database=os.getenv("INFLUXDB_DATABASE", "")
#         )

#         # טאג קבוע יחיד
#         self.fixed_tags = {
#             "device_id": "FIXED01"
#         }

#     @staticmethod
#     def generate_unique_records(num_records: int):
#         """Generate records with fixed tag and changing value"""
#         base_ns = time.time_ns()
#         return [{
#             "value": float(i),                 # value משתנה בכל רשומה
#             "timestamp_ns": base_ns + i
#         } for i in range(num_records)]

#     def split_fields_tags(self, records):
#         """Convert dict records -> Influx Points"""
#         points = []
#         for r in records:
#             p = Point("perf_test")
#             # Tag קבוע
#             for k, v in self.fixed_tags.items():
#                 p.tag(k, str(v))
#             # Field משתנה
#             p.field("value", r["value"])
#             # Timestamp
#             p.time(r["timestamp_ns"], write_precision="ns")
#             points.append(p)
#         return points

#     def send_records(self, points, **kwargs):
#         """Measure and write points"""
#         start = time.time()
#         self.client.write(points)
#         duration = time.time() - start
#         print(f"✅ Wrote {len(points)} points in {duration:.3f} sec")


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

        # טאג קבוע יחיד
        self.fixed_tags = {"device_id": "FIXED01"}

    @staticmethod
    def generate_unique_records(num_records: int):
        """Generate records with fixed tag and changing value"""
        base_ns = time.time_ns()
        return [{
            "value": float(i),               # value משתנה בכל רשומה
            "timestamp_ns": base_ns + i
        } for i in range(num_records)]

    def split_fields_tags(self, records):
        """Convert dict records -> Influx Points (Line Protocol ready)"""
        points = []
        for r in records:
            p = Point("perf_test")
            # Tag קבוע
            for k, v in self.fixed_tags.items():
                p.tag(k, str(v))
            # Field משתנה
            p.field("value", r["value"])
            # Timestamp
            p.time(r["timestamp_ns"], write_precision="ns")
            points.append(p)
        return points

    def send_records(self, points, **kwargs):
        """Abstract method - implemented by subclasses"""
        raise NotImplementedError("Subclasses must implement send_records")
