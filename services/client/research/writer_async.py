import os
import sys
import asyncio
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..","..","..")))
from src.utils.decorators import log_latency
from services.client.research.base_writer import BaseInfluxWriter


class AsyncWriter(BaseInfluxWriter):
    async def _send_batch(self, batch_points):
        await asyncio.to_thread(self.client.write, batch_points)

    @log_latency
    def send_records(self, points, batch_size=50000):
        async def run_all():
            tasks = []
            for i in range(0, len(points), batch_size):
                batch = points[i:i+batch_size]
                tasks.append(asyncio.create_task(self._send_batch(batch)))
            await asyncio.gather(*tasks)
        asyncio.run(run_all())


if __name__ == "__main__":
    writer = AsyncWriter()
    records = writer.generate_unique_records(1_000_000)
    points = writer.split_fields_tags(records)
    writer.send_records(points)
