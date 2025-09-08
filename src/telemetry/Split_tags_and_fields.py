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
        "timestamp_ns", 
        "value_bits",   
        "unit_code",    
        "scale_1eN",    
        "crc32c",    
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
        if isinstance(value, (int, float, bool)):
            return float(value) if isinstance(value, int) else value
        return str(value)

    @staticmethod
    def split_tags_and_fields(data: dict, schema: dict = None):
        if not isinstance(data, dict):
            raise ValueError(f"Expected dict for data, got {type(data)}")

        tags, fields = {}, {}

        for name, value in data.items():
            if value is None:
                continue

            meta = schema.get(name, {}) if schema else {}
            kind = SplitTagsAndFields.classify_field(name, meta)

            if kind == "tag":
                tags[name] = str(value)
            else:
                fields[name] = SplitTagsAndFields.normalize_value(value)

        return tags, fields
