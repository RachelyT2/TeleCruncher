# check_redis.py
import sys
import os
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.append(BASE_DIR)
from collections import Counter
from dotenv import load_dotenv
from src.utils.redis_client import redis_client 
from src.telemetry.schema_loader import SCHEMA_METADATA

load_dotenv(".env") 

try:
    redis_client.ping()
    print(f"✅ Connected to Redis at {redis_client.connection_pool.connection_kwargs['host']}:{redis_client.connection_pool.connection_kwargs['port']}, DB: {redis_client.connection_pool.connection_kwargs['db']}\n")
except Exception as e:
    print(f"❌ Redis connection failed: {e}")
    exit(1)

def get_tag_frequencies(schema_id: int, tag_name: str):

    redis_key = f"schema:{schema_id}:tag:{tag_name}"
    return redis_client.hgetall(redis_key)  

for schema_id, schema in SCHEMA_METADATA.items():
    tags = schema.get("tags", [])
    for tag_name in tags:
        freqs = get_tag_frequencies(schema_id, tag_name)
        if not freqs:
            continue
        counter = Counter(freqs)
        print(f"Schema: {schema_id}, Tag: {tag_name}")
        print(f"  Total unique values: {len(counter)}")
        print(f"  Most common values:")
        for val, count in counter.most_common(5):  
            print(f"    {val} -> {count} times")
        print("-" * 50)
