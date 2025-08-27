# ingest_service/schema_mapper.py

class SchemaMapper:
    """
    Classify fields dynamically into tags or fields for InfluxDB.
    """

    @staticmethod
    def classify_field(name: str, meta: dict) -> str:
        dtype = meta.get("type")

        # Always tag identifiers / version info
        if "id" in name.lower() or "version" in name.lower():
            return "tag"

        # Small enums (categorical values) -> tag
        if dtype == "enum" and len(meta.get("values", [])) <= 10:
            return "tag"

        # Booleans can work as tags
        if dtype == "bool":
            return "tag"

        # Otherwise treat as field (numerical / time-based values)
        return "field"

    @staticmethod
    def split_tags_and_fields(data: dict, schema: dict):
        """
        Given data dict and schema definition,
        return (tags, fields) for InfluxDB Point.
        """
        tags = {}
        fields = {}

        for name, value in data.items():
            meta = schema.get(name, {})
            kind = SchemaMapper.classify_field(name, meta)

            if kind == "tag":
                tags[name] = str(value)  # tags חייבים להיות string
            else:
                fields[name] = value

        return tags, fields
