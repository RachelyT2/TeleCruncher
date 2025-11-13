import os
import sys
import time
from dotenv import load_dotenv
from influxdb_client_3 import InfluxDBClient3

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.append(BASE_DIR)

ENV_PATH = os.path.join(BASE_DIR, "configs", ".env")
load_dotenv(dotenv_path=ENV_PATH)


class LPWriterBatch:
    def __init__(self, batch_size=50_000):
        self.client = InfluxDBClient3(
            host=os.getenv("INFLUXDB_HOST", ""),
            token=os.getenv("INFLUXDB_TOKEN", ""),
            database=os.getenv("INFLUXDB_DATABASE", "")
        )
        self.batch_size = batch_size
        self.tag1_values = [f"device_id=FIXED{i:02d}" for i in range(1, 6)]
        self.tag2_values = [f"region=R{i}" for i in range(1, 6)]

    def stream_lp_records(self, num_records: int):
        start_time = time.time()
        base_ns = time.time_ns()

        for batch_start in range(0, num_records, self.batch_size):
            batch_end = min(batch_start + self.batch_size, num_records)

            payload = "\n".join(
                f"perf_test,{self.tag1_values[j % 5]},{self.tag2_values[(j // 5) % 5]} "
                f"value1={float(j)},value2={j % 100},value3={(j * 2) % 500},value4={(j * j) % 1000} {base_ns + j}"
                for j in range(batch_start, batch_end)
            )

            self.client.write(record=payload, no_sync=False)

            print(f"📤 Sent batch {batch_start}-{batch_end} ({batch_end-batch_start} records)")

        duration = time.time() - start_time
        print(f"✅ Wrote {num_records} LP lines in {duration:.3f} sec (batched)")


if __name__ == "__main__":
    writer = LPWriterBatch(batch_size=50_000)  # אפשר לשחק עם הגודל
    writer.stream_lp_records(num_records=1_000_000)
