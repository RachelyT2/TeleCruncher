# import os
# import sys
# import time
# import threading
# import queue
# import pandas as pd
# import numpy as np
# from dotenv import load_dotenv
# from influxdb_client_3 import InfluxDBClient3

# BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
# sys.path.append(BASE_DIR)
# from src.utils.decorators import log_latency

# ENV_PATH = os.path.join(BASE_DIR, "configs", ".env")
# load_dotenv(dotenv_path=ENV_PATH)

# class DFWriterUltraPipeline:
#     def __init__(self, workers=8, batch_size=50_000):
#         self.client = InfluxDBClient3(
#             host=os.getenv("INFLUXDB_HOST", ""),
#             token=os.getenv("INFLUXDB_TOKEN", ""),
#             database=os.getenv("INFLUXDB_DATABASE", "")
#         )
#         self.tag1_values = [f"FIXED{i:02d}" for i in range(1, 6)]
#         self.tag2_values = [f"R{i}" for i in range(1, 6)]
#         self.workers = workers
#         self.batch_size = batch_size
#         self.queue = queue.Queue(maxsize=workers * 2)
#         self.stop_event = threading.Event()

#     def _worker(self):
#         while not self.stop_event.is_set():
#             try:
#                 batch_df = self.queue.get(timeout=0.2)
#             except queue.Empty:
#                 continue
#             if batch_df is None:
#                 break

#             # כתיבה מהירה ל-DB
#             self.client.write(
#                 record=batch_df,
#                 data_frame_measurement_name="test_4",
#                 data_frame_timestamp_column="time",
#                 data_frame_tag_columns=["device_id","region"]
#             )
#             self.queue.task_done()

#     def generate_batches(self, num_records: int):
#         base_ns = time.time_ns()
#         all_batches = []

#         for i in range(0, num_records, self.batch_size):
#             end_idx = min(i + self.batch_size, num_records)
#             size = end_idx - i

#             df = pd.DataFrame({
#                 "time": np.arange(base_ns + i, base_ns + end_idx, dtype=np.int64),
#                 "device_id": [self.tag1_values[j % 5] for j in range(i, end_idx)],
#                 "region": [self.tag2_values[(j // 5) % 5] for j in range(i, end_idx)],
#                 "value1": np.arange(i, end_idx, dtype=np.float64),
#                 "value2": np.arange(i, end_idx, dtype=np.int64) % 100,
#                 "value3": (np.arange(i, end_idx, dtype=np.int64) * 2) % 500,
#                 "value4": (np.arange(i, end_idx, dtype=np.int64) ** 2) % 1000,
#             })

#             all_batches.append(df)

#         return all_batches

#     @log_latency
#     def write_batches(self, all_batches):
#         threads = [threading.Thread(target=self._worker, daemon=True) for _ in range(self.workers)]
#         for t in threads:
#             t.start()

#         for batch in all_batches:
#             self.queue.put(batch)

#         self.queue.join()
#         self.stop_event.set()
#         for _ in threads:
#             self.queue.put(None)
#         for t in threads:
#             t.join()


# if __name__ == "__main__":
#     writer = DFWriterUltraPipeline(workers=8, batch_size=50_000)
#     batches = writer.generate_batches(num_records=1_000_000)
#     writer.write_batches(batches)

import os
import sys
import time
from io import StringIO
from concurrent.futures import ThreadPoolExecutor, as_completed
from dotenv import load_dotenv
from influxdb_client_3 import InfluxDBClient3

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.append(BASE_DIR)
from src.utils.decorators import log_latency

ENV_PATH = os.path.join(BASE_DIR, "configs", ".env")
load_dotenv(dotenv_path=ENV_PATH)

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
                    f"test_1,{t1},{t2} value1={v1},value2={v2},value3={v3},value4={v4} {base_ns + j}\n"
                )
            all_batches.append(buf.getvalue())

        return all_batches

    @log_latency
    def write_batches(self, all_batches):
        with ThreadPoolExecutor(max_workers=self.workers) as executor:
            futures = [executor.submit(self._write_batch, batch) for batch in all_batches]
            for future in as_completed(futures):
                future.result()

if __name__ == "__main__":
    writer = LPWriterUltraPipeline(workers=8, batch_size=50_000)
    batches = writer.generate_batches(num_records=1_000_000)
    writer.write_batches(batches)
