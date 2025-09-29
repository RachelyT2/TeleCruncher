# import os
# import sys
# import time
# from dotenv import load_dotenv
# from influxdb_client_3 import InfluxDBClient3
# from concurrent.futures import ThreadPoolExecutor, as_completed

# BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
# sys.path.append(BASE_DIR)
# from src.utils.decorators import log_latency

# ENV_PATH = os.path.join(BASE_DIR, "configs", ".env")
# load_dotenv(dotenv_path=ENV_PATH)

# class LPWriterUltraPipeline:
#     def __init__(self, workers=8, batch_size=50_000):
#         self.client = InfluxDBClient3(
#             host=os.getenv("INFLUXDB_HOST", ""),
#             token=os.getenv("INFLUXDB_TOKEN", ""),
#             database=os.getenv("INFLUXDB_DATABASE", "")
#         )
#         # פרקטים: רשימות מוכנות של tags
#         self.tag1_values = [f"device_id=FIXED{i:02d}" for i in range(1, 6)]
#         self.tag2_values = [f"region=R{i}" for i in range(1, 6)]
#         self.workers = workers
#         self.batch_size = batch_size

#     def generate_batches(self, num_records: int):
#         """Generator שמייצר batchים במהירות עם פרקטים מכווצים."""
#         base_ns = time.time_ns()
#         for start in range(0, num_records, self.batch_size):
#             end = min(start + self.batch_size, num_records)
#             buf = bytearray()
#             for j in range(start, end):
#                 t1 = self.tag1_values[j % 5]
#                 t2 = self.tag2_values[(j // 5) % 5]
#                 # פרקטים – מחושב בפורמט אחד מהיר ויעיל
#                 buf.extend(
#                     f"test_1,{t1},{t2} value1={float(j)},value2={j % 100},value3={(j*2)%500},value4={(j*j)%1000} {base_ns + j}\n".encode("utf-8")
#                 )
#             yield buf.decode("utf-8")  # InfluxDB דורש מחרוזת UTF-8

#     @log_latency
#     def send_batches(self, batches):
#         """שולח את כל הבצ’ים במקביל ל-InfluxDB."""
#         with ThreadPoolExecutor(max_workers=self.workers) as executor:
#             futures = [executor.submit(self._send_batch, batch) for batch in batches]
#             for future in as_completed(futures):
#                 future.result()

#     def _send_batch(self, batch_str: str):
#         """שולח batch למערכת."""
#         self.client.write(record=batch_str, no_sync=True)

# if __name__ == "__main__":
#     writer = LPWriterUltraPipeline(workers=8, batch_size=50_000)

#     # מדידת זמן יצירה
#     start_gen = time.time()
#     batches = list(writer.generate_batches(num_records=1_000_000))
#     end_gen = time.time()
#     print(f"Time to generate batches: {(end_gen - start_gen)*1000:.2f} ms")

#     # מדידת זמן שליחה
#     start_send = time.time()
#     writer.send_batches(batches)
#     end_send = time.time()
#     print(f"Time to send batches: {(end_send - start_send)*1000:.2f} ms")


# import os
# import sys
# import time
# from dotenv import load_dotenv
# from influxdb_client_3 import InfluxDBClient3
# from concurrent.futures import ThreadPoolExecutor, as_completed

# BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
# sys.path.append(BASE_DIR)
# from src.utils.decorators import log_latency

# ENV_PATH = os.path.join(BASE_DIR, "configs", ".env")
# load_dotenv(dotenv_path=ENV_PATH)

# class LPWriterUltraPipeline:
#     def __init__(self, workers=8, batch_size=50_000):
#         self.client = InfluxDBClient3(
#             host=os.getenv("INFLUXDB_HOST", ""),
#             token=os.getenv("INFLUXDB_TOKEN", ""),
#             database=os.getenv("INFLUXDB_DATABASE", "")
#         )
#         self.tag1_values = [f"device_id=FIXED{i:02d}" for i in range(1, 6)]
#         self.tag2_values = [f"region=R{i}" for i in range(1, 6)]
#         self.workers = workers
#         self.batch_size = batch_size

#     def generate_batches(self, num_records: int):
#         """Generator שמייצר batchים במהירות גבוהה עם bytearray"""
#         base_ns = time.time_ns()
#         for i in range(0, num_records, self.batch_size):
#             end_idx = min(i + self.batch_size, num_records)
#             buf = bytearray()
#             for j in range(i, end_idx):
#                 t1 = self.tag1_values[j % 5]
#                 t2 = self.tag2_values[(j // 5) % 5]
#                 v1, v2, v3, v4 = float(j), j % 100, (j*2) % 500, (j*j) % 1000
#                 line = f"test_1,{t1},{t2} value1={v1},value2={v2},value3={v3},value4={v4} {base_ns + j}\n"
#                 buf.extend(line.encode("utf-8"))
#             yield buf.decode("utf-8")  # InfluxDB דורש מחרוזת UTF-8

#     @log_latency
#     def send_batches(self, batches):
#         """שולח את כל הבצ’ים במקביל"""
#         with ThreadPoolExecutor(max_workers=self.workers) as executor:
#             futures = [executor.submit(self._send_batch, batch) for batch in batches]
#             for future in as_completed(futures):
#                 future.result()

#     def _send_batch(self, batch_str: str):
#         """שולח batch ל-InfluxDB"""
#         self.client.write(record=batch_str, no_sync=True)

# if __name__ == "__main__":
#     writer = LPWriterUltraPipeline(workers=8, batch_size=50_000)

#     # מדידת זמן יצירה
#     start_gen = time.time()
#     batches = list(writer.generate_batches(num_records=1_000_000))
#     end_gen = time.time()
#     print(f"Time to generate batches: {(end_gen - start_gen)*1000:.2f} ms")

#     # מדידת זמן שליחה
#     start_send = time.time()
#     writer.send_batches(batches)
#     end_send = time.time()
#     print(f"Time to send batches: {(end_send - start_send)*1000:.2f} ms")


import os
import sys
import time
from dotenv import load_dotenv
from influxdb_client_3 import InfluxDBClient3
from concurrent.futures import ThreadPoolExecutor, as_completed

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

    def generate_batch_str(self, start_idx, end_idx, base_ns):
        """יוצר batch אחד כ-string במהירות עם פרקטים מכווצים"""
        lines = bytearray()
        for j in range(start_idx, end_idx):
            t1 = self.tag1_values[j % 5]
            t2 = self.tag2_values[(j // 5) % 5]
            lines.extend(
                f"test_1,{t1},{t2} value1={float(j)},value2={j % 100},value3={(j*2)%500},value4={(j*j)%1000} {base_ns + j}\n".encode("utf-8")
            )
        return lines.decode("utf-8")

    @log_latency
    def generate_and_send(self, num_records: int):
        """Generator + ThreadPoolExecutor: יוצר ושולח במקביל תוך כדי זרימה"""
        base_ns = time.time_ns()
        with ThreadPoolExecutor(max_workers=self.workers) as executor:
            futures = []
            for start in range(0, num_records, self.batch_size):
                end = min(start + self.batch_size, num_records)
                batch_str = self.generate_batch_str(start, end, base_ns)
                futures.append(executor.submit(self._send_batch, batch_str))
            # מחכים להשלמת כל המשימות
            for future in as_completed(futures):
                future.result()

    def _send_batch(self, batch_str: str):
        """שולח batch ל-InfluxDB"""
        self.client.write(record=batch_str, no_sync=True)


if __name__ == "__main__":
    writer = LPWriterUltraPipeline(workers=8, batch_size=50_000)

    start_total = time.time()
    writer.generate_and_send(num_records=1_000_000)
    end_total = time.time()
    print(f"Total time (generate + send): {(end_total - start_total)*1000:.2f} ms")
