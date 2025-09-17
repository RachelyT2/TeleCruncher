import os
import sys
import asyncio
from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.append(BASE_DIR)
ENV_PATH = os.path.join(BASE_DIR, "configs", ".env")
load_dotenv(dotenv_path=ENV_PATH)
from src.utils.decorators import log_latency
from services.client.research.base_writer import BaseInfluxWriter

class FastAsyncInfluxWriter(BaseInfluxWriter):
    """Fast writer using asyncio + multithreading + batching"""
    
    def __init__(self):
        super().__init__()

    def _send_batch(self, batch):
        """Blocking batch write"""
        try:
            self.client.write(batch)
            return len(batch)
        except Exception as e:
            print(f"❌ Error writing batch: {e}")
            return 0

    @log_latency
    async def send_records(self, points, batch_size=50_000, max_workers=8):
        """Fast hybrid writer (async + multithreading + batching)"""
        loop = asyncio.get_running_loop()
        total = 0
        batches = [points[i:i + batch_size] for i in range(0, len(points), batch_size)]

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            tasks = [loop.run_in_executor(executor, self._send_batch, b) for b in batches]
            for fut in asyncio.as_completed(tasks):
                total += await fut

        print(f"✅ Done! Wrote {total} points in total.")


async def main():
    writer = FastAsyncInfluxWriter()

    NUM_RECORDS = 1_000_000
    records = writer.generate_unique_records(NUM_RECORDS)
    points = writer.split_fields_tags(records)
    await writer.send_records(points, batch_size=50_000, max_workers=8)

if __name__ == "__main__":
    asyncio.run(main())
