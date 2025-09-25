# import os
# import sys
# from concurrent.futures import ThreadPoolExecutor, as_completed
# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..","..","..")))
# from src.utils.decorators import log_latency
# from services.client.research.base_writer import BaseInfluxWriter

# class ThreadedWriter(BaseInfluxWriter):
#     def _send_batch(self, batch_points):
#         try:
#             self.client.write(record=batch_points)
#             return len(batch_points)
#         except Exception as e:
#             print(f"❌ Error writing batch: {e}")
#             return 0

#     @log_latency
#     def send_records(self, points, batch_size=50000, max_workers=8):
#         futures = []
#         with ThreadPoolExecutor(max_workers=max_workers) as executor:
#             for i in range(0, len(points), batch_size):
#                 batch = points[i:i+batch_size]
#                 futures.append(executor.submit(self._send_batch, batch))

#             total_written = sum(f.result() for f in as_completed(futures))

#         print(f"✅ Done! Wrote {total_written} points in total.")


# if __name__ == "__main__":
#     writer = ThreadedWriter()
#     records = writer.generate_unique_records(1_000_000)
#     points = writer.split_fields_tags(records)
#     writer.send_records(points)

# import os
# import sys
# import time
# import threading
# import queue
# from io import StringIO
# from dotenv import load_dotenv
# from influxdb_client_3 import InfluxDBClient3


# BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
# sys.path.append(BASE_DIR)
# from src.utils.decorators import log_latency

# ENV_PATH = os.path.join(BASE_DIR, "configs", ".env")
# load_dotenv(dotenv_path=ENV_PATH)

# class LPWriterUltraPipeline:
#     def __init__(self, workers=8, batch_size=100_000):
#         self.client = InfluxDBClient3(
#             host=os.getenv("INFLUXDB_HOST", ""),
#             token=os.getenv("INFLUXDB_TOKEN", ""),
#             database=os.getenv("INFLUXDB_DATABASE", "")
#         )
#         self.tag1_values = [f"device_id=FIXED{i:02d}" for i in range(1, 6)]
#         self.tag2_values = [f"region=R{i}" for i in range(1, 6)]
#         self.workers = workers
#         self.batch_size = batch_size
#         self.queue = queue.Queue(maxsize=workers * 2)
#         self.stop_event = threading.Event()

#     def _worker(self):
#         while not self.stop_event.is_set():
#             try:
#                 payload = self.queue.get(timeout=0.2)
#             except queue.Empty:
#                 continue
#             if payload is None:
#                 break
#             self.client.write(record=payload, no_sync=True)
#             self.queue.task_done()
#     @log_latency
#     def stream_lp_records(self, num_records: int):
#         start_time = time.time()
#         base_ns = time.time_ns()

#         # הפעלת סרדים
#         threads = [threading.Thread(target=self._worker, daemon=True) for _ in range(self.workers)]
#         for t in threads:
#             t.start()

#         # ייצור batchים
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
#                     f"test_1,{t1},{t2} value1={v1},value2={v2},value3={v3},value4={v4} {base_ns + j}\n"
#                 )
#             self.queue.put(buf.getvalue())

#         # סיום
#         self.queue.join()
#         self.stop_event.set()
#         for _ in threads:
#             self.queue.put(None)
#         for t in threads:
#             t.join()

#         duration = time.time() - start_time
#         print(f"✅ Wrote {num_records} LP lines in {duration:.3f} sec using {self.workers} worker threads")


# if __name__ == "__main__":
#     writer = LPWriterUltraPipeline(workers=8, batch_size=50_000)
#     writer.stream_lp_records(num_records=1_000_000)

import os
import sys
import time
import threading
import queue
from io import StringIO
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
        self.queue = queue.Queue(maxsize=workers * 2)
        self.stop_event = threading.Event()

    def _worker(self):
        while not self.stop_event.is_set():
            try:
                payload = self.queue.get(timeout=0.2)
            except queue.Empty:
                continue
            if payload is None:
                break
            self.client.write(record=payload, no_sync=True)
            self.queue.task_done()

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
        threads = [threading.Thread(target=self._worker, daemon=True) for _ in range(self.workers)]
        for t in threads:
            t.start()

        for batch in all_batches:
            self.queue.put(batch)

        self.queue.join()
        self.stop_event.set()
        for _ in threads:
            self.queue.put(None)
        for t in threads:
            t.join()

if __name__ == "__main__":
    writer = LPWriterUltraPipeline(workers=8, batch_size=50_000)
    batches = writer.generate_batches(num_records=1_000_000)
    writer.write_batches(batches)
