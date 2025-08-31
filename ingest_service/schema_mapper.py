class SchemaMapper:
    """
    Classify fields dynamically into tags or fields for InfluxDB.
    Handles flat schema and converts values to consistent types.
    """

    TAG_KEYS = {"device_id_ascii", "gpu_index", "scope"}  

    @staticmethod
    def classify_field(name: str, meta: dict) -> str:
        """
        Decide whether a field should be a 'tag' or 'field'.
        """
        if name in SchemaMapper.TAG_KEYS:
            return "tag"

        dtype = meta.get("type", "").lower()
        if dtype == "enum":
            return "tag"

        return "field"

    @staticmethod
    def split_tags_and_fields(data: dict, schema: dict):
        """
        Given a flat data dict and schema dict, split into tags and fields.
        Converts values to safe types for InfluxDB.
        """
        tags = {}
        fields = {}

        for name, value in data.items():
            if value is None:
                continue

            meta = schema.get(name, {})
            kind = SchemaMapper.classify_field(name, meta)

            if kind == "tag":
                # always string
                tags[name] = str(value)
            else:
                # numerical conversion for fields
                if name == "value_bits":
                    fields[name] = str(value)     
                elif name == "value_parsed":
                    if isinstance(value, bool):
                        fields[name] = 1.0 if value else 0.0
                    elif isinstance(value, int):
                        fields[name] = float(value)
                    elif isinstance(value, float):
                        fields[name] = value
                    else:
                        fields[name] = str(value)
                elif isinstance(value, bool):
                    fields[name] = value
                elif isinstance(value, int):
                    fields[name] = float(value)
                elif isinstance(value, float):
                    fields[name] = value
                else:
                    fields[name] = str(value)

        return tags, fields
