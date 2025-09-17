import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..","..")))
from src.utils.decorators import log_latency
from services.client.research.base_writer import BaseInfluxWriter

class SyncWriter(BaseInfluxWriter):
    @log_latency
    def send_records(self, points, batch_size=50000):
        for i in range(0, len(points), batch_size):
            self.client.write(record=points[i:i+batch_size])


if __name__ == "__main__":
    writer = SyncWriter()
    records = writer.generate_unique_records(1_000_000)
    points = writer.split_fields_tags(records)
    writer.send_records(points)
