# import os
# import sys
# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..","..","..")))

# from src.utils.decorators import log_latency
# from services.client.research.base_writer import BaseInfluxWriter

# class SyncWriter(BaseInfluxWriter):
#     @log_latency
#     def send_records(self, points, batch_size=50_000):
#         for i in range(0, len(points), batch_size):
#             batch = points[i:i+batch_size]
#             self.client.write(
#                 record=batch,
#                 no_sync=True,          # אל תבצע fsync בכל batch
#             )

# if __name__ == "__main__":
#     writer = SyncWriter()
    
#     records = writer.generate_unique_records(1_000_000)
#     points = writer.split_fields_tags(records)
    
#     writer.send_records(points)



# import os
# import sys
# import time
# from dotenv import load_dotenv
# from influxdb_client_3 import InfluxDBClient3

# BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
# sys.path.append(BASE_DIR)

# ENV_PATH = os.path.join(BASE_DIR, "configs", ".env")
# load_dotenv(dotenv_path=ENV_PATH)

# class LPWriterFast:
#     def __init__(self):
#         self.client = InfluxDBClient3(
#             host=os.getenv("INFLUXDB_HOST", ""),
#             token=os.getenv("INFLUXDB_TOKEN", ""),
#             database=os.getenv("INFLUXDB_DATABASE", "")
#         )
#         self.fixed_tag = "device_id=FIXED01"

#     def stream_lp_records(self, num_records, batch_size=50_000):
#         """צור ושלח LP ישירות בזרימה, batch מופרד ב-\\n"""
#         start_time = time.time()
#         base_ns = time.time_ns()

#         for i in range(0, num_records, batch_size):
#             batch_records = [
#                 f"perf_test,{self.fixed_tag} value={float(j)} {base_ns + j}"
#                 for j in range(i, min(i + batch_size, num_records))
#             ]
#             batch_payload = "\n".join(batch_records)
#             self.client.write(record=batch_payload, no_sync=True)

#         duration = time.time() - start_time
#         print(f"✅ Wrote {num_records} LP lines in {duration:.3f} sec")

# if __name__ == "__main__":
#     writer = LPWriterFast()
#     writer.stream_lp_records(num_records=1_000_000, batch_size=50_000)


# import os
# import sys
# import time
# from concurrent.futures import ThreadPoolExecutor, as_completed
# from dotenv import load_dotenv
# from influxdb_client_3 import InfluxDBClient3

# BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
# sys.path.append(BASE_DIR)

# ENV_PATH = os.path.join(BASE_DIR, "configs", ".env")
# load_dotenv(dotenv_path=ENV_PATH)

# class LPWriterMT:
#     def __init__(self, workers=4):
#         self.client = InfluxDBClient3(
#             host=os.getenv("INFLUXDB_HOST", ""),
#             token=os.getenv("INFLUXDB_TOKEN", ""),
#             database=os.getenv("INFLUXDB_DATABASE", "")
#         )
#         self.fixed_tag = "device_id=FIXED01"
#         self.workers = workers

#     def _send_batch(self, start_idx, end_idx, base_ns):
#         batch_records = [
#             f"perf_test,{self.fixed_tag} value={float(j)} {base_ns + j}"
#             for j in range(start_idx, end_idx)
#         ]
#         batch_payload = "\n".join(batch_records)
#         self.client.write(record=batch_payload, no_sync=True)
#         return end_idx - start_idx

#     def stream_lp_records(self, num_records, batch_size=50_000):
#         start_time = time.time()
#         base_ns = time.time_ns()

#         futures = []
#         with ThreadPoolExecutor(max_workers=self.workers) as executor:
#             for i in range(0, num_records, batch_size):
#                 futures.append(
#                     executor.submit(
#                         self._send_batch,
#                         i,
#                         min(i + batch_size, num_records),
#                         base_ns
#                     )
#                 )

#             total_sent = 0
#             for f in as_completed(futures):
#                 total_sent += f.result()

#         duration = time.time() - start_time
#         print(f"✅ Wrote {total_sent} LP lines in {duration:.3f} sec using {self.workers} threads")

# if __name__ == "__main__":
#     writer = LPWriterMT(workers=8) 
#     writer.stream_lp_records(num_records=1_000_000, batch_size=50_000)

# import os
# import sys
# import time
# from io import StringIO
# from concurrent.futures import ThreadPoolExecutor, as_completed
# from dotenv import load_dotenv
# from influxdb_client_3 import InfluxDBClient3

# BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
# sys.path.append(BASE_DIR)

# ENV_PATH = os.path.join(BASE_DIR, "configs", ".env")
# load_dotenv(dotenv_path=ENV_PATH)

# class LPWriterUltraFast:
#     def __init__(self, workers=8):
#         self.client = InfluxDBClient3(
#             host=os.getenv("INFLUXDB_HOST", ""),
#             token=os.getenv("INFLUXDB_TOKEN", ""),
#             database=os.getenv("INFLUXDB_DATABASE", "")
#         )
#         # נגדיר מראש 5 טאגים אפשריים (ללא random)
#         self.tag1_values = [f"device_id=FIXED{i:02d}" for i in range(1, 6)]
#         self.tag2_values = [f"region=R{i}" for i in range(1, 6)]
#         self.workers = workers

#     def _send_batch(self, start_idx, end_idx, base_ns):
#         buf = StringIO()
#         for j in range(start_idx, end_idx):
#             # חישוב אינדקסים בצורה דטרמיניסטית (בלי random)
#             t1 = self.tag1_values[j % 5]
#             t2 = self.tag2_values[(j // 5) % 5]

#             # נכניס 4 ערכים
#             v1 = float(j)
#             v2 = j % 100
#             v3 = (j * 2) % 500
#             v4 = (j * j) % 1000

#             buf.write(
#                 f"perf_test,{t1},{t2} value1={v1},value2={v2},value3={v3},value4={v4} {base_ns + j}\n"
#             )

#         batch_payload = buf.getvalue()
#         buf.close()

#         self.client.write(record=batch_payload, no_sync=True)
#         return end_idx - start_idx

#     def stream_lp_records(self, num_records, batch_size=100_000):
#         start_time = time.time()
#         base_ns = time.time_ns()

#         futures = []
#         with ThreadPoolExecutor(max_workers=self.workers) as executor:
#             for i in range(0, num_records, batch_size):
#                 futures.append(
#                     executor.submit(
#                         self._send_batch,
#                         i,
#                         min(i + batch_size, num_records),
#                         base_ns
#                     )
#                 )

#             total_sent = 0
#             for f in as_completed(futures):
#                 total_sent += f.result()

#         duration = time.time() - start_time
#         print(f"✅ Wrote {total_sent} LP lines in {duration:.3f} sec using {self.workers} threads")


# if __name__ == "__main__":
#     writer = LPWriterUltraFast(workers=8)
#     writer.stream_lp_records(num_records=1_000_000, batch_size=20_000)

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
