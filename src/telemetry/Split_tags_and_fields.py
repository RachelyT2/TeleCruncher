class SplitTagsAndFields:
    TAG_KEYS = {
        "device_id_ascii",
        "gpu_index",
        "scope",
        "block_id",
        "thread_id",
        "metric_id",
    }

    FIELD_KEYS = {
        "value_bits",
    }

    @staticmethod
    def classify_field(name: str, meta: dict) -> str:
   
        if name in SplitTagsAndFields.TAG_KEYS:
            return "tag"
        if name in SplitTagsAndFields.FIELD_KEYS:
            return "field"
        if isinstance(meta, dict) and meta.get("type", "").lower() == "enum":
            return "tag"
        return "field"

    @staticmethod
    def normalize_value(value):
 
        if value is None:
            return None
        if isinstance(value, bool):
            return value
        if isinstance(value, int):
            return float(value)
        if isinstance(value, float):
            return value
        return str(value)

    @staticmethod
    def split_tags_and_fields(data: dict, schema: dict = None):

        if not isinstance(data, dict):
            raise ValueError(f"Expected dict for data, got {type(data)}")

        tags, fields = {}, {}
        timestamp = None

        for name, value in data.items():
            if value is None:
                continue

            if name == "timestamp_ns":
                try:
                    timestamp = int(value)
                except (ValueError, TypeError):
                    raise ValueError(f"Invalid timestamp value: {value}")
                continue

            meta = schema.get(name, {}) if schema else {}
            kind = SplitTagsAndFields.classify_field(name, meta)

            if kind == "tag":
                tags[name] = str(value)
            else:
                fields[name] = SplitTagsAndFields.normalize_value(value)

        return tags, fields, timestamp
