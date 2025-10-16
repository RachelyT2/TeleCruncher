class SplitTagsAndFields:
    @staticmethod
    def classify_field(name: str, meta: dict = None, schema_meta: dict = None) -> str:
        if schema_meta:
            tags_list = set(schema_meta.get("tags", []))
            fields_list = set(schema_meta.get("fields", []))
            if name in tags_list:
                return "tag"
            if name in fields_list:
                return "field"
        return "field"

    @staticmethod
    def normalize_value(value):
        if value is None:
            return None
        if isinstance(value, bool):
            return value
        if isinstance(value, int):
            return int(value)
        if isinstance(value, float):
            return float(value)
        return str(value)

    @staticmethod
    def split_tags_and_fields(data: dict, schema: dict = None, schema_meta: dict = None):

        if not isinstance(data, dict):
            raise ValueError(f"Expected dict for data, got {type(data)}")

        tags, fields = {}, {}
        timestamp = None

        for name, value in data.items():
            if value is None:
                continue
            if name == "timestamp_ns" or name == "timestamp":
                try:
                    timestamp = int(value)
                    print(f"[split_tags_and_fields] Got timestamp: {timestamp} ({hex(timestamp)})")

                except (ValueError, TypeError):
                    raise ValueError(f"Invalid timestamp value: {value}")
                continue

            meta = {}
            if isinstance(schema, dict):
                meta = schema.get(name, {})

            kind = SplitTagsAndFields.classify_field(name, meta, schema_meta)
            
            if kind == "tag":
                tags[name] = str(value)
            else:
                fields[name] = SplitTagsAndFields.normalize_value(value)
        if timestamp is not None:
            timestamp = int(timestamp)

        return tags, fields, timestamp
