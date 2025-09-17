import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..","..","..")))
from src.utils.decorators import log_latency
from services.client.research.base_writer import BaseInfluxWriter

class ThreadedWriter(BaseInfluxWriter):
    def _send_batch(self, batch_points):
        try:
            self.client.write(record=batch_points)
            return len(batch_points)
        except Exception as e:
            print(f"❌ Error writing batch: {e}")
            return 0

    @log_latency
    def send_records(self, points, batch_size=50000, max_workers=8):
        futures = []
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            for i in range(0, len(points), batch_size):
                batch = points[i:i+batch_size]
                futures.append(executor.submit(self._send_batch, batch))

            total_written = sum(f.result() for f in as_completed(futures))

        print(f"✅ Done! Wrote {total_written} points in total.")


if __name__ == "__main__":
    writer = ThreadedWriter()
    records = writer.generate_unique_records(1_000_000)
    points = writer.split_fields_tags(records)
    writer.send_records(points)
