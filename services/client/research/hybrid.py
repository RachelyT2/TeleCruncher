import os
import sys
import asyncio
from concurrent.futures import ThreadPoolExecutor
import random
import string
import time
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.append(BASE_DIR)
ENV_PATH = os.path.join(BASE_DIR, "configs", ".env")
load_dotenv(dotenv_path=ENV_PATH)

from src.utils.decorators import log_latency
from influxdb_client_3 import InfluxDBClient3

# -------------------------------
# Compact Line Protocol Writer
# -------------------------------
class FastLineProtocolWriter:
    def __init__(self):
        self.client = InfluxDBClient3(
            host=os.getenv("INFLUXDB_HOST", ""),
            token=os.getenv("INFLUXDB_TOKEN", ""),
            database=os.getenv("INFLUXDB_DATABASE", "")
        )

    @staticmethod
    def generate_line(seq_no, base_ns):
        device_id = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
        gpu_index = random.randint(0, 15)
        timestamp_ns = base_ns + seq_no
        l1_total = random.randint(10_000, 500_000)
        l1_hits = random.randint(0, l1_total)
        l1_misses = l1_total - l1_hits
        l2_total = random.randint(5_000, 250_000)
        l2_hits = random.randint(0, l2_total)
        l2_misses = l2_total - l2_hits

        # Inject anomalies
        if seq_no % 2000 == 0 and seq_no != 0:
            l1_misses *= 10
            l2_misses *= 5
        if seq_no % 5000 == 0 and seq_no != 0:
            l1_hits = 0
            l2_hits = 0

        line = (f"gpu_cache,device_id={device_id},gpu_index={gpu_index} "
                f"l1_hits={l1_hits},l1_misses={l1_misses},"
                f"l2_hits={l2_hits},l2_misses={l2_misses} {timestamp_ns}")
        return line

    async def send_batch(self, batch_lines):
        data = "\n".join(batch_lines)
        max_retries = 3
        for attempt in range(max_retries):
            try:
                await asyncio.to_thread(self.client.write, data)
                return len(batch_lines)
            except Exception as e:
                print(f"❌ Batch write failed (attempt {attempt+1}): {e}")
                await asyncio.sleep(0.05)
        return 0

    @log_latency
    async def send_records(self, num_records, batch_size=10_000, max_workers=16):
        base_ns = time.time_ns()
        lines = [self.generate_line(i, base_ns) for i in range(num_records)]
        batches = [lines[i:i+batch_size] for i in range(0, len(lines), batch_size)]
        print(f"🟢 Total batches: {len(batches)}, batch size: {batch_size}")

        total_written = 0
        loop = asyncio.get_running_loop()
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            tasks = [loop.run_in_executor(executor, lambda b=b: asyncio.run(self.send_batch(b))) for b in batches]
            for fut in asyncio.as_completed(tasks):
                total_written += await fut

        print(f"✅ Done! Wrote {total_written} points in total.")

# -------------------------------
# Main
# -------------------------------
async def main():
    writer = FastLineProtocolWriter()
    NUM_RECORDS = 1_000_000
    await writer.send_records(NUM_RECORDS, batch_size=50_000, max_workers=16)

if __name__ == "__main__":
    asyncio.run(main())
