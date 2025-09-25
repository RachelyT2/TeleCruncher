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
    def __init__(self, workers=8, batch_size=100_000):
        self.client = InfluxDBClient3(
            host=os.getenv("INFLUXDB_HOST", ""),
            token=os.getenv("INFLUXDB_TOKEN", ""),
            database=os.getenv("INFLUXDB_DATABASE", "")
        )
        self.tag1_values = [f"device_id=FIXED{i:02d}" for i in range(1, 6)]
        self.tag2_values = [f"region=R{i}" for i in range(1, 6)]
        self.workers = workers
        self.batch_size = batch_size
        self.queue = queue.Queue(maxsize=workers * 4)

    @log_latency
    def _write_payload(self, payload: str):
        """מדידת זמן מדויקת של כל batch"""
        start = time.time()
        self.client.write(record=payload, no_sync=True)
        end = time.time()
        print(f"⏱ Batch write took {end - start:.3f} sec")

    def _worker(self):
        while True:
            payload = self.queue.get()
            if payload is None:
                self.queue.task_done()
                break
            self._write_payload(payload)
            self.queue.task_done()

    def _generate_batch(self, start_idx: int, end_idx: int, base_ns: int):
        buf = StringIO()
        for j in range(start_idx, end_idx):
            t1 = self.tag1_values[j % 5]
            t2 = self.tag2_values[(j // 5) % 5]
            v1 = float(j)
            v2 = j % 100
            v3 = (j * 2) % 500
            v4 = (j * j) % 1000
            buf.write(
                f"test_1,{t1},{t2} value1={v1},value2={v2},value3={v3},value4={v4} {base_ns + j}\n"
            )
        return buf.getvalue()

    def stream_lp_records(self, num_records: int):
        base_ns = time.time_ns()

        # start worker threads
        threads = [threading.Thread(target=self._worker) for _ in range(self.workers)]
        for t in threads:
            t.start()

        overall_start = time.time()

        # generate and queue batches
        for i in range(0, num_records, self.batch_size):
            end_idx = min(i + self.batch_size, num_records)
            batch = self._generate_batch(i, end_idx, base_ns)
            self.queue.put(batch)

        # stop workers
        for _ in threads:
            self.queue.put(None)

        self.queue.join()
        for t in threads:
            t.join()

        overall_end = time.time()
        print(f"✅ Wrote {num_records} LP lines in {overall_end - overall_start:.3f} sec using {self.workers} threads")


if __name__ == "__main__":
    writer = LPWriterUltraPipeline(workers=8, batch_size=100_000)
    writer.stream_lp_records(num_records=1_000_000)
