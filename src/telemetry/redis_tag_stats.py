from src.utils.redis_client import redis_client
from src.telemetry.schema_loader import SCHEMA_METADATA
from typing import Dict, Any


class RedisTagStats:
    """
    A helper class that updates tag-value frequency counters in Redis.

    Example Redis structure:
      schema:5:tag:device_id_ascii  →  {"AB": 17, "CN": 4}
    """

    @staticmethod
    def update_tag_frequencies(schema_id: int, telemetry: Dict[str, Any]) -> None:

        schema = SCHEMA_METADATA.get(schema_id)
        if not schema:
            return  # Unknown schema, skip

        tags = schema.get("tags", [])
        for tag_name in tags:
            value = telemetry.get(tag_name)
            if value is None:
                continue 
            redis_key = f"schema:{schema_id}:tag:{tag_name}"

            redis_client.hincrby(redis_key, str(value), 1)

    @staticmethod
    def get_tag_frequencies(schema_id: int, tag_name: str) -> Dict[str, int]:
        redis_key = f"schema:{schema_id}:tag:{tag_name}"
        return redis_client.hgetall(redis_key)
