# # check_redis.py
# import sys
# import os
# BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
# sys.path.append(BASE_DIR)
# from collections import Counter
# from dotenv import load_dotenv
# from src.utils.redis_client import redis_client 
# from src.telemetry.schema_loader import SCHEMA_METADATA

# load_dotenv(".env") 

# try:
#     redis_client.ping()
#     print(f"✅ Connected to Redis at {redis_client.connection_pool.connection_kwargs['host']}:{redis_client.connection_pool.connection_kwargs['port']}, DB: {redis_client.connection_pool.connection_kwargs['db']}\n")
# except Exception as e:
#     print(f"❌ Redis connection failed: {e}")
#     exit(1)

# def get_tag_frequencies(schema_id: int, tag_name: str):

#     redis_key = f"schema:{schema_id}:tag:{tag_name}"
#     return redis_client.hgetall(redis_key)  

# for schema_id, schema in SCHEMA_METADATA.items():
#     tags = schema.get("tags", [])
#     for tag_name in tags:
#         freqs = get_tag_frequencies(schema_id, tag_name)
#         if not freqs:
#             continue
#         counter = Counter(freqs)
#         print(f"Schema: {schema_id}, Tag: {tag_name}")
#         print(f"  Total unique values: {len(counter)}")
#         print(f"  Most common values:")
#         for val, count in counter.most_common(5):  
#             print(f"    {val} -> {count} times")
#         print("-" * 50)

import csv
import random
from time import time_ns

# --- הגדרות ---
NUM_ROWS = 50
OUTPUT_FILE = "fake_telemetry_1.csv"

# נקודת התחלה: לפני שבוע (7 ימים) ב-ns
SECONDS_IN_WEEK = 7 * 24 * 60 * 60
BASE_TIMESTAMP = time_ns() - SECONDS_IN_WEEK * 1_000_000_000

# פרש של דקה בין רשומות (60 שניות ב-ns)
TIME_INCREMENT_NS = 60 * 1_000_000_000

DEVICES = ["DEV001", "DEV002"]
GPUS = ["GPUA0011", "GPUA0012"]
SCOPES = ["DEVICE", "BLOCK"]

# --- יצירת קובץ ---
with open(OUTPUT_FILE, mode='w', newline='') as file:
    writer = csv.writer(file)
    
    # כותרת
    writer.writerow([
        "schema_id", "device_id_ascii", "gpu_index", "seq_no", "timestamp_ns", "scope",
        "l1_hits", "l1_misses", "l1_evictions", "l1_bytes",
        "l2_hits", "l2_misses", "l2_evictions", "l2_bytes", "crc32c"
    ])
    
    # יצירת נתונים
    for i in range(NUM_ROWS):
        device_id = random.choice(DEVICES)
        gpu = random.choice(GPUS)
        scope = random.choice(SCOPES)
        timestamp = BASE_TIMESTAMP + i * TIME_INCREMENT_NS
        
        # יצירת ערכים רנדומליים ריאליסטיים
        l1_hits = random.randint(80_000, 120_000)
        l1_misses = random.randint(1_000, 10_000)
        l1_evictions = random.randint(50, 500)
        l1_bytes = random.randint(2_000_000, 6_000_000)
        
        l2_hits = random.randint(40_000, 60_000)
        l2_misses = random.randint(3_000, 15_000)
        l2_evictions = random.randint(50, 300)
        l2_bytes = random.randint(4_000_000, 8_000_000)
        
        crc32c = random.randint(0, 4_000_000_000)
        
        writer.writerow([
            2, device_id, 0, i, timestamp, scope,
            l1_hits, l1_misses, l1_evictions, l1_bytes,
            l2_hits, l2_misses, l2_evictions, l2_bytes, crc32c
        ])

print(f"✅ נוצר קובץ {OUTPUT_FILE} עם {NUM_ROWS} רשומות בהצלחה!")
