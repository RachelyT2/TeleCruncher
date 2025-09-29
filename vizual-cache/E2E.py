# import os
# import sys
# import random
# import string
# import struct
# import pandas as pd
# import matplotlib.pyplot as plt
# import pyarrow as pa
# from datetime import datetime
# import matplotlib.dates as mdates

# BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
# sys.path.append(BASE_DIR)

# from src.utils.logging_config import setup_logging
# logger = setup_logging()

# RECORD_FORMAT = "8sBIQQQQQ"
# RECORD_SIZE = struct.calcsize(RECORD_FORMAT)

# def generate_telemetry(seq_no, base_ns):
#     device_id = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
#     gpu_index = random.randint(0, 15)
#     timestamp_ns = base_ns + seq_no * 1_000_000
#     l1_total = random.randint(100_000, 300_000)
#     l1_hits = random.randint(0, l1_total)
#     l1_misses = l1_total - l1_hits
#     l2_total = random.randint(50_000, 150_000)
#     l2_hits = random.randint(0, l2_total)
#     l2_misses = l2_total - l2_hits

#     if seq_no < 50:
#         l1_hits = 0
#         l1_misses = l1_total
#         l2_hits = 0
#         l2_misses = l2_total
#     elif 200 <= seq_no <= 210:
#         l1_hits = l1_total * 3
#         l2_hits = l2_total * 4
#     elif 400 <= seq_no <= 420:
#         l1_hits = 0
#         l2_hits = 0
#         l1_misses = l1_total
#         l2_misses = l2_total

#     return {
#         "device_id": device_id,
#         "gpu_index": gpu_index,
#         "seq_no": seq_no,
#         "timestamp_ns": min(timestamp_ns, (1 << 64) - 1),
#         "l1_hits": l1_hits,
#         "l1_misses": l1_misses,
#         "l2_hits": l2_hits,
#         "l2_misses": l2_misses,
#     }

# def generate_telemetry_data(num_records=500):
#     base_ns = int(datetime.now().timestamp() * 1e9)
#     return [generate_telemetry(seq_no, base_ns) for seq_no in range(num_records)]

# def write_to_binary_file(data, file_path):
#     with open(file_path, "wb") as f:
#         for record in data:
#             packed = struct.pack(
#                 RECORD_FORMAT,
#                 record["device_id"].encode("ascii"),
#                 record["gpu_index"],
#                 record["seq_no"],
#                 record["timestamp_ns"],
#                 record["l1_hits"],
#                 record["l1_misses"],
#                 record["l2_hits"],
#                 record["l2_misses"]
#             )
#             f.write(packed)

# def read_binary_to_dataframe(file_path):
#     records = []
#     with open(file_path, "rb") as f:
#         while chunk := f.read(RECORD_SIZE):
#             unpacked = struct.unpack(RECORD_FORMAT, chunk)
#             records.append({
#                 "device_id": unpacked[0].decode("ascii").strip(),
#                 "gpu_index": unpacked[1],
#                 "seq_no": unpacked[2],
#                 "timestamp_ns": unpacked[3],
#                 "l1_hits": unpacked[4],
#                 "l1_misses": unpacked[5],
#                 "l2_hits": unpacked[6],
#                 "l2_misses": unpacked[7],
#             })
#     return pd.DataFrame(records)

# def write_to_influxdb(df, schema_id):
#     from src.io.influx_writer import InfluxWriterLP
#     db = InfluxWriterLP()
#     for _, row in df.iterrows():
#         record_data = {
#             "device_id": row["device_id"],
#             "gpu_index": row["gpu_index"],
#             "seq_no": row["seq_no"],
#             "l1_hits": row["l1_hits"],
#             "l1_misses": row["l1_misses"],
#             "l2_hits": row["l2_hits"],
#             "l2_misses": row["l2_misses"],
#             "timestamp": row["timestamp_ns"]
#         }
#         db.write(measurement="gpu_cache_1", data=record_data, schema_id=schema_id)
#     db.flush_remaining()

# def query_from_influxdb(query):
#     from src.io.influx_writer import InfluxWriterLP
#     db = InfluxWriterLP()
#     table = db.db.query(query)
#     if isinstance(table, pa.Table):
#         return table.to_pandas()
#     return table

# def plot_gpu_cache(df):
#     df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ns')
#     for col in ['l1_hits', 'l2_hits']:
#         mean, std = df[col].mean(), df[col].std()
#         df = df[(df[col] < mean + 3*std)]

#     fig, axes = plt.subplots(2, 1, figsize=(14, 10), sharex=True)
#     axes[0].plot(df['timestamp'], df['l1_hits'], label='L1 Hits', color='blue')
#     axes[0].plot(df['timestamp'], df['l1_misses'], label='L1 Misses', color='orange')
#     axes[0].set_title("GPU L1 Cache Telemetry")
#     axes[0].legend()
#     axes[0].grid(True, alpha=0.3)

#     axes[1].plot(df['timestamp'], df['l2_hits'], label='L2 Hits', color='green')
#     axes[1].plot(df['timestamp'], df['l2_misses'], label='L2 Misses', color='red')
#     axes[1].set_title("GPU L2 Cache Telemetry")
#     axes[1].legend()
#     axes[1].grid(True, alpha=0.3)

#     axes[1].xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
#     axes[1].xaxis.set_major_locator(mdates.MinuteLocator(interval=1))
#     axes[1].xaxis.set_minor_locator(mdates.SecondLocator(interval=10))
#     axes[1].tick_params(axis='x', which='major', labelsize=10, rotation=45)

#     plt.xlabel("Time")
#     plt.tight_layout()
#     plt.show()

# if __name__ == "__main__":
#     try:
#         # data = generate_telemetry_data(500)
#         # binary_file = "telemetry_data.bin"
#         # write_to_binary_file(data, binary_file)
#         # df = read_binary_to_dataframe(binary_file)
#         # schema_id = 2
#         # write_to_influxdb(df, schema_id)
#         query = 'SELECT * FROM "gpu_cache_1" ORDER BY time DESC LIMIT 500'
#         result_df = query_from_influxdb(query)
#         if isinstance(result_df, pd.DataFrame) and not result_df.empty:
#             plot_gpu_cache(result_df)
#         else:
#             logger.warning("No data returned from InfluxDB.")
#     except Exception as e:
#         logger.error(f"Error occurred: {e}")

# # import os
# # import sys
# # import random
# # import string
# # import struct
# # import pandas as pd
# # import matplotlib.pyplot as plt
# # import pyarrow as pa
# # from datetime import datetime
# # import matplotlib.dates as mdates

# # BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
# # sys.path.append(BASE_DIR)

# # from src.utils.logging_config import setup_logging
# # logger = setup_logging()

# # from src.telemetry.codec import TelemetryCodec

# # RECORD_FORMAT = "8sBIQQQQQ"
# # RECORD_SIZE = struct.calcsize(RECORD_FORMAT)

# # # ===== 1. Generate telemetry data =====
# # def generate_telemetry(seq_no, base_ns):
# #     device_id = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
# #     gpu_index = random.randint(0, 15)
# #     timestamp_ns = base_ns + seq_no * 1_000_000
# #     l1_total = random.randint(100_000, 300_000)
# #     l1_hits = random.randint(0, l1_total)
# #     l1_misses = l1_total - l1_hits
# #     l2_total = random.randint(50_000, 150_000)
# #     l2_hits = random.randint(0, l2_total)
# #     l2_misses = l2_total - l2_hits

# #     if seq_no < 50:
# #         l1_hits = 0
# #         l1_misses = l1_total
# #         l2_hits = 0
# #         l2_misses = l2_total
# #     elif 200 <= seq_no <= 210:
# #         l1_hits = l1_total * 3
# #         l2_hits = l2_total * 4
# #     elif 400 <= seq_no <= 420:
# #         l1_hits = 0
# #         l2_hits = 0
# #         l1_misses = l1_total
# #         l2_misses = l2_total

# #     return {
# #         "device_id": device_id,
# #         "gpu_index": gpu_index,
# #         "seq_no": seq_no,
# #         "timestamp_ns": min(timestamp_ns, (1 << 64) - 1),
# #         "l1_hits": l1_hits,
# #         "l1_misses": l1_misses,
# #         "l2_hits": l2_hits,
# #         "l2_misses": l2_misses,
# #     }

# # def generate_telemetry_data(num_records=500):
# #     base_ns = int(datetime.now().timestamp() * 1e9)
# #     return [generate_telemetry(seq_no, base_ns) for seq_no in range(num_records)]

# # # ===== 2. Write to binary =====
# # def write_to_binary_file(data, file_path):
# #     with open(file_path, "wb") as f:
# #         for record in data:
# #             packed = struct.pack(
# #                 RECORD_FORMAT,
# #                 record["device_id"].encode("ascii"),
# #                 record["gpu_index"],
# #                 record["seq_no"],
# #                 record["timestamp_ns"],
# #                 record["l1_hits"],
# #                 record["l1_misses"],
# #                 record["l2_hits"],
# #                 record["l2_misses"]
# #             )
# #             f.write(packed)

# # # ===== 3. Read binary using TelemetryCodec =====
# # def read_binary_with_codec(file_path, codec: TelemetryCodec):
# #     records = []
# #     with open(file_path, "rb") as f:
# #         idx = 0
# #         while chunk := f.read(RECORD_SIZE):
# #             # Using your codec
# #             result = codec.decode_packet(chunk)
# #             if result.ok:
# #                 records.append(result.data)
# #             else:
# #                 logger.warning(f"Failed to decode record {idx}: {result.error}")
# #             idx += 1
# #     return pd.DataFrame(records)

# # # ===== 4. Write to InfluxDB =====
# # def write_to_influxdb(df, schema_id):
# #     from src.io.influx_writer import InfluxWriterLP
# #     db = InfluxWriterLP()
# #     for _, row in df.iterrows():
# #         record_data = {
# #             "device_id": row["device_id"],
# #             "gpu_index": row["gpu_index"],
# #             "seq_no": row["seq_no"],
# #             "l1_hits": row["l1_hits"],
# #             "l1_misses": row["l1_misses"],
# #             "l2_hits": row["l2_hits"],
# #             "l2_misses": row["l2_misses"],
# #             "timestamp": row["timestamp_ns"]
# #         }
# #         db.write(measurement="gpu_cache_7", data=record_data, schema_id=schema_id)
# #     db.flush_remaining()

# # # ===== 5. Query InfluxDB =====
# # def query_from_influxdb(query):
# #     from src.io.influx_writer import InfluxWriterLP
# #     db = InfluxWriterLP()
# #     table = db.db.query(query)
# #     if isinstance(table, pa.Table):
# #         return table.to_pandas()
# #     return table

# # # ===== 6. Plot metrics =====
# # def plot_gpu_cache(df):
# #     df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ns')
# #     for col in ['l1_hits', 'l2_hits']:
# #         mean, std = df[col].mean(), df[col].std()
# #         df = df[df[col] < mean + 3*std]

# #     fig, axes = plt.subplots(2, 1, figsize=(14, 10), sharex=True)
# #     axes[0].plot(df['timestamp'], df['l1_hits'], label='L1 Hits', color='blue')
# #     axes[0].plot(df['timestamp'], df['l1_misses'], label='L1 Misses', color='orange')
# #     axes[0].set_title("GPU L1 Cache Telemetry")
# #     axes[0].legend()
# #     axes[0].grid(True, alpha=0.3)

# #     axes[1].plot(df['timestamp'], df['l2_hits'], label='L2 Hits', color='green')
# #     axes[1].plot(df['timestamp'], df['l2_misses'], label='L2 Misses', color='red')
# #     axes[1].set_title("GPU L2 Cache Telemetry")
# #     axes[1].legend()
# #     axes[1].grid(True, alpha=0.3)

# #     axes[1].xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
# #     axes[1].xaxis.set_major_locator(mdates.MinuteLocator(interval=1))
# #     axes[1].xaxis.set_minor_locator(mdates.SecondLocator(interval=10))
# #     axes[1].tick_params(axis='x', which='major', labelsize=10, rotation=45)

# #     plt.xlabel("Time")
# #     plt.tight_layout()
# #     plt.show()

# # # ===== MAIN =====
# # if __name__ == "__main__":
# #     try:
# #         codec = TelemetryCodec(os.path.join(BASE_DIR,"src" , "schemas","schema", "gpu_compute_efficiency.schema.json"))  # Load your schema

# #         # Generate data and write binary
# #         data = generate_telemetry_data(500)
# #         binary_file = "telemetry_data.bin"
# #         write_to_binary_file(data, binary_file)

# #         # Read binary using codec
# #         df = read_binary_with_codec(binary_file, codec)

# #         # Write to InfluxDB
# #         schema_id = 2
# #         write_to_influxdb(df, schema_id)

# #         # Query from DB
# #         query = 'SELECT * FROM "gpu_cache_7" ORDER BY time DESC LIMIT 500'
# #         result_df = query_from_influxdb(query)

# #         if not result_df.empty:
# #             plot_gpu_cache(result_df)
# #         else:
# #             logger.warning("No data returned from InfluxDB.")

# #     except Exception as e:
# #         logger.error(f"Error occurred: {e}")

import os
import sys
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from datetime import datetime

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.append(BASE_DIR)

from src.utils.logging_config import setup_logging
logger = setup_logging()

from src.io.influx_writer import InfluxWriterLP

def plot_gpu_cache(df: pd.DataFrame):
    # המרת timestamp nanoseconds ל-datetime
    if 'time' not in df.columns:
        logger.error("Column 'time' not found in DataFrame")
        return

    df['timestamp'] = pd.to_datetime(df['time'], unit='ns')

    # הסרת חריגים לפי 3 סטיות תקן
    for col in ['l1_hits', 'l2_hits']:
        if col in df.columns:
            mean, std = df[col].mean(), df[col].std()
            df = df[(df[col] < mean + 3*std)]
        else:
            logger.warning(f"Column {col} not found in DataFrame")

    fig, axes = plt.subplots(2, 1, figsize=(14, 10), sharex=True)

    # גרף L1
    if 'l1_hits' in df.columns and 'l1_misses' in df.columns:
        axes[0].plot(df['timestamp'], df['l1_hits'], label='L1 Hits', color='blue')
        axes[0].plot(df['timestamp'], df['l1_misses'], label='L1 Misses', color='orange')
        axes[0].set_title("GPU L1 Cache Telemetry")
        axes[0].legend()
        axes[0].grid(True, alpha=0.3)

    # גרף L2
    if 'l2_hits' in df.columns and 'l2_misses' in df.columns:
        axes[1].plot(df['timestamp'], df['l2_hits'], label='L2 Hits', color='green')
        axes[1].plot(df['timestamp'], df['l2_misses'], label='L2 Misses', color='red')
        axes[1].set_title("GPU L2 Cache Telemetry")
        axes[1].legend()
        axes[1].grid(True, alpha=0.3)

    axes[1].xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
    axes[1].xaxis.set_major_locator(mdates.MinuteLocator(interval=1))
    axes[1].xaxis.set_minor_locator(mdates.SecondLocator(interval=10))
    axes[1].tick_params(axis='x', which='major', labelsize=10, rotation=45)

    plt.xlabel("Time")
    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    try:
        query = 'SELECT * FROM "gpu_cache_telemetry_v1" ORDER BY time DESC LIMIT 500'
        db = InfluxWriterLP()
        result_df = db.db.query(query).to_pandas()

        if isinstance(result_df, pd.DataFrame) and not result_df.empty:
            # המרה לשדות מספריים למניעת שגיאות
            for col in ['seq_no', 'l1_hits', 'l1_misses', 'l2_hits', 'l2_misses']:
                if col in result_df.columns:
                    result_df[col] = pd.to_numeric(result_df[col], errors='coerce')

            plot_gpu_cache(result_df)
        else:
            logger.warning("No data returned from InfluxDB.")

    except Exception as e:
        logger.error(f"Error occurred: {e}")
