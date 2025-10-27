# import os
# import sys
# import time
# from io import StringIO
# from concurrent.futures import ThreadPoolExecutor, as_completed
# from dotenv import load_dotenv
# from influxdb_client_3 import InfluxDBClient3

# BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
# sys.path.append(BASE_DIR)
# from src.utils.decorators import log_latency

# ENV_PATH = os.path.join(BASE_DIR, "configs", ".env")
# load_dotenv(dotenv_path=ENV_PATH)
# from src.utils.logging_config import setup_logging

# logger = setup_logging()

# class LPWriterUltraPipeline:
#     def __init__(self, workers=8, batch_size=50_000):
#         self.client = InfluxDBClient3(
#             host=os.getenv("INFLUXDB_HOST", ""),
#             token=os.getenv("INFLUXDB_TOKEN", ""),
#             database=os.getenv("INFLUXDB_DATABASE", "")
#         )
#         self.tag1_values = [f"device_id=FIXED{i:02d}" for i in range(1, 6)]
#         self.tag2_values = [f"region=R{i}" for i in range(1, 6)]
#         self.workers = workers
#         self.batch_size = batch_size

#     def _write_batch(self, payload: str):
#         self.client.write(record=payload, no_sync=True)
#         return len(payload.splitlines())

#     def generate_batches(self, num_records: int):
#         base_ns = time.time_ns()
#         all_batches = []

#         for i in range(0, num_records, self.batch_size):
#             buf = StringIO()
#             end_idx = min(i + self.batch_size, num_records)
#             for j in range(i, end_idx):
#                 t1 = self.tag1_values[j % 5]
#                 t2 = self.tag2_values[(j // 5) % 5]
#                 v1 = float(j)
#                 v2 = j % 100
#                 v3 = (j * 2) % 500
#                 v4 = (j * j) % 1000
#                 buf.write(
#                     f"test_3,{t1},{t2} value1={v1},value2={v2},value3={v3},value4={v4} {base_ns + j}\n"
#                 )
#             all_batches.append(buf.getvalue())

#         return all_batches

#     @log_latency
#     def write_batches(self, all_batches):
#         with ThreadPoolExecutor(max_workers=self.workers) as executor:
#             futures = [executor.submit(self._write_batch, batch) for batch in all_batches]
#             sum_lines = 0
#             for future in as_completed(futures):
#                 sum_lines += future.result()
#         return sum_lines

# if __name__ == "__main__":
#     NUM_RECORDS = 1000000
#     telemetry_records = generate_unique_records(NUM_RECORDS)
#     points = split_fields_tags(telemetry_records)

import os
import sys
import time
from io import StringIO
from concurrent.futures import ThreadPoolExecutor, as_completed
from dotenv import load_dotenv
from influxdb_client_3 import InfluxDBClient3

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)
from src.utils.decorators import log_latency

ENV_PATH = os.path.join(BASE_DIR, "configs", ".env")
load_dotenv(dotenv_path=ENV_PATH)
from src.utils.logging_config import setup_logging

logger = setup_logging(source="client")

class LPWriterUltraPipeline:
    def __init__(self, workers=8, batch_size=50_000):
        self.client = InfluxDBClient3(
            host=os.getenv("INFLUXDB_HOST", ""),
            token=os.getenv("INFLUXDB_TOKEN", ""),
            database=os.getenv("INFLUXDB_DATABASE", "")
        )
        self.tag1_values = [f"device_id=FIXED{i:02d}" for i in range(1, 6)]
        self.tag2_values = [f"region=R{i}" for i in range(1, 6)]
        self.workers = workers
        self.batch_size = batch_size

    def _write_batch(self, payload: str):
        self.client.write(record=payload, no_sync=True)
        return len(payload.splitlines())

    def generate_batches(self, num_records: int):
        base_ns = time.time_ns()
        all_batches = []

        for i in range(0, num_records, self.batch_size):
            buf = StringIO()
            end_idx = min(i + self.batch_size, num_records)
            for j in range(i, end_idx):
                t1 = self.tag1_values[j % 5]
                t2 = self.tag2_values[(j // 5) % 5]
                v1 = float(j)
                v2 = j % 100
                v3 = (j * 2) % 500
                v4 = (j * j) % 1000
                buf.write(
                    f"test_3,{t1},{t2} value1={v1},value2={v2},value3={v3},value4={v4} {base_ns + j}\n"
                )
            all_batches.append(buf.getvalue())

        return all_batches

    @log_latency
    def write_batches(self, all_batches):
        with ThreadPoolExecutor(max_workers=self.workers) as executor:
            futures = [executor.submit(self._write_batch, batch) for batch in all_batches]
            sum_lines = 0
            for future in as_completed(futures):
                sum_lines += future.result()
        return sum_lines

if __name__ == "__main__":
    writer = LPWriterUltraPipeline(workers=8, batch_size=50_000)
    batches = writer.generate_batches(num_records=1_000_000)
    points_written = writer.write_batches(batches)
    logger.info(f"Wrote {points_written} points to InfluxDB in {writer.write_batches.last_latency:.2f} ms; start={writer.write_batches.last_start_time}")
