import os
import sys
import asyncio
from concurrent.futures import ThreadPoolExecutor
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..","..","..")))
from src.utils.decorators import log_latency
from services.client.research.base_writer import BaseInfluxWriter

class HybridWriter(BaseInfluxWriter):
    async def _async_write(self, batch_points):
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, lambda: self.client.write(record=batch_points))

    @log_latency
    def send_records(self, points, batch_size=50000, max_workers=4):
        batches = [points[i:i+batch_size] for i in range(0, len(points), batch_size)]
        total_written = 0

        async def main():
            nonlocal total_written
            with ThreadPoolExecutor(max_workers=max_workers):
                tasks = [asyncio.create_task(self._async_write(batch)) for batch in batches]
                for coro in asyncio.as_completed(tasks):
                    try:
                        await coro
                        total_written += batch_size
                    except Exception as e:
                        print(f"❌ Error writing batch: {e}")

        asyncio.run(main())
        print(f"✅ Done! Wrote {total_written} points in total.")


if __name__ == "__main__":
    writer = HybridWriter()
    records = writer.generate_unique_records(1_000_000)
    points = writer.split_fields_tags(records)
    writer.send_records(points)
