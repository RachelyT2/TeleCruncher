class Split_tags_and_fields:
    """
    A helper class to classify fields into tags or fields for InfluxDB.
    Handles schema-based classification and value normalization.
    """

    # Fields that should always be treated as tags
    TAG_KEYS = {"device_id_ascii", "gpu_index", "scope"}

    @staticmethod
    def classify_field(name: str, meta: dict) -> str:
        """
        Determine whether a field should be a 'tag' or 'field'
        based on schema metadata or predefined rules.
        """
        if name in Split_tags_and_fields.TAG_KEYS:
            return "tag"
        if isinstance(meta, dict) and meta.get("type", "").lower() == "enum":
            return "tag"
        return "field"

    @staticmethod
    def normalize_value(value):
        """
        Convert values into safe types for InfluxDB storage.
        - Integers → float
        - Floats → float
        - Booleans → bool
        - Others → string
        """
        if value is None:
            return None
        if isinstance(value, (int, float, bool)):
            return float(value) if isinstance(value, int) else value
        return str(value)

    @staticmethod
    def split_tags_and_fields(data: dict, schema: dict):
        """
        Split the incoming data into tags and fields.
        Tags are indexed for filtering, fields are for actual measurements.
        """
        if not isinstance(data, dict):
            raise ValueError(f"Expected dict for data, got {type(data)}")

        tags, fields = {}, {}

        for name, value in data.items():
            if value is None:
                continue

            meta = schema.get(name, {})
            kind = Split_tags_and_fields.classify_field(name, meta)

            if kind == "tag":
                tags[name] = str(value)
            else:
                fields[name] = Split_tags_and_fields.normalize_value(value)

        return tags, fields