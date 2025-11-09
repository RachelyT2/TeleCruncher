"""
Updated Binary schema processor with enhanced enum support
"""

from typing import Dict, Any, Optional, List
import json
import os

# Check numpy availability
try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

class BinarySchemaProcessor:
    """Binary schema processor with enhanced enum support for new format"""
    
    def __init__(self, schema: Dict[str, Any], types_file: Optional[str] = None):
        """
        Initialize the binary schema processor
        
        Args:
            schema: Schema dictionary containing field definitions
            types_file: Optional path to external types mapping file
        """
        self.schema = schema
        self.schema_name = schema.get("schema_name", "unknown")
        self.endianness = schema.get("endianness", "little")
        self.total_bits = schema.get("total_bits", 0)
        self.validation = schema.get("validation", {})
        
        # Load type mapping
        self.type_mapping = self._load_type_mapping(types_file)
        
        # Parse schema fields
        self.fields = []
        self.fields_by_name = {}
        
        for field_name, field_info in schema.items():
            if field_name in ["schema_name", "endianness", "total_bits", "validation"]:#, "timestamp", "timestamp_ns"]:
                continue
                
            # Parse bit position
            pos_str = field_info.get("pos", "0-7")
            start_bit, end_bit = map(int, pos_str.split("-"))
            
            # Map type according to mapping
            original_type = field_info.get("type", "uint8")
            mapped_type = self._map_type(original_type)
            
            field_data = {
                "name": field_name,
                "type": mapped_type,
                "original_type": original_type,
                "bits": field_info.get("bits", 8),
                "start_bit": start_bit,
                "end_bit": end_bit,
                "desc": field_info.get("desc", ""),
                "enum": self._process_enum(field_info),
                "min": field_info.get("min"),
                "max": field_info.get("max"),
                "na_value": field_info.get("na_value"),  
                "na_conditions": field_info.get("na_conditions") if field_info.get("na_conditions") is not None else {},
                "values": field_info.get("values", []), 
                "interpret": field_info.get("interpret", {}),
                "depends_on": field_info.get("depends_on"),
                "rules": field_info.get("rules"),
                "original_info": field_info
            }
            
            self.fields.append(field_data)
            self.fields_by_name[field_name] = field_data
        
        # Sort by bit position
        self.fields.sort(key=lambda x: x["start_bit"])
        
        # Validate schema
        self._validate_schema()
    
    def _load_type_mapping(self, types_file: Optional[str]) -> Dict[str, str]:
        """
        Load type mapping from external file
        
        Args:
            types_file: Path to JSON file containing type mappings
            
        Returns:
            Dictionary mapping original types to target types
        """
        if types_file and os.path.exists(types_file):
            try:
                with open(types_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Warning: Could not load types file: {e}")
        
        # Default mapping updated for new schema
        return {
            "uint8": "np.uint8",
            "int8": "np.int8", 
            "uint16": "np.uint16",
            "uint32": "np.uint32",
            "uint64": "np.uint64",
            "int64": "np.int64",
            "float32": "np.float32",
            "bytes": "np.bytes_",
            "enum": "np.uint8"  # Default for enums
        }
    
    def _map_type(self, original_type: str) -> str:
        """
        Map type from schema to Python/NumPy type
        
        Args:
            original_type: Original type string from schema
            
        Returns:
            Mapped type string
        """
        if original_type == "enum":
            return "np.uint8"  # enums are stored as uint8
        return self.type_mapping.get(original_type, "np.uint8")
    
    def _process_enum(self, field_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process enum from new format with values array
        
        Args:
            field_info: Field information dictionary
            
        Returns:
            Dictionary mapping enum indices to values
        """
        if field_info.get("type") != "enum":
            return {}
        
        values = field_info.get("values", [])
        if not values:
            return {}
        
        # Create numeric mapping to values (index -> value)
        enum_map = {}
        for i, value in enumerate(values):
            enum_map[str(i)] = value
        
        return enum_map
    
    def get_enum_values(self, field_name: str) -> List[str]:
        """
        Get enum values for a field
        
        Args:
            field_name: Name of the enum field
            
        Returns:
            List of enum string values
        """
        field = self.fields_by_name.get(field_name)
        if field and field.get("values"):
            return field["values"]
        return []
    
    def get_enum_index(self, field_name: str, value: str) -> Optional[int]:
        """
        Get enum index for a string value
        
        Args:
            field_name: Name of the enum field
            value: String value to find
            
        Returns:
            Index of the value, or None if not found
        """
        field = self.fields_by_name.get(field_name)
        if field and field.get("values"):
            try:
                return field["values"].index(value)
            except ValueError:
                pass
        return None
    
    def validate_enum_value(self, field_name: str, index: int) -> bool:
        """
        Validate that an enum index is valid
        
        Args:
            field_name: Name of the enum field
            index: Index to validate
            
        Returns:
            True if valid, False otherwise
        """
        field = self.fields_by_name.get(field_name)
        if field and field.get("values"):
            return 0 <= index < len(field["values"])
        return False
    
    def validate_constrained_value(self, field_name: str, value: Any) -> bool:
        """
        Validate value against field constraints
        
        Args:
            field_name: Name of the field
            value: Value to validate
            
        Returns:
            True if valid, False otherwise
        """
        field = self.fields_by_name.get(field_name)
        if not field:
            return False
        
        min_val = field.get("min")
        max_val = field.get("max")
        
        if min_val is not None and value < min_val:
            return False
        if max_val is not None and value > max_val:
            return False
            
        return True
    
    def _validate_schema(self):
        """
        Validate the new schema format with enhanced checks
        
        Raises:
            ValueError: If schema validation fails
        """
        if not self.fields:
            raise ValueError("Schema contains no valid fields")
        
        # Check for bit overlaps
        for i in range(len(self.fields) - 1):
            current = self.fields[i]
            next_field = self.fields[i + 1]
            
            if current["end_bit"] >= next_field["start_bit"]:
                raise ValueError(
                    f"Bit overlap between {current['name']} ({current['start_bit']}-{current['end_bit']}) "
                    f"and {next_field['name']} ({next_field['start_bit']}-{next_field['end_bit']})"
                )
        
        # Check total bits
        if self.fields:
            last_field = self.fields[-1]
            actual_bits = last_field["end_bit"] + 1
            
            if self.total_bits > 0 and actual_bits > self.total_bits:
                raise ValueError(
                    f"Schema fields extend beyond total_bits ({self.total_bits}): actual bits used = {actual_bits}"
                )
        
        # Validate enum fields
        for field in self.fields:
            if field["original_type"] == "enum":
                values = field.get("values", [])
                if not values:
                    raise ValueError(f"Enum field '{field['name']}' has no values defined")
                
                # Check if enum fits in allocated bits
                max_index = len(values) - 1
                max_bits_needed = max_index.bit_length() if max_index > 0 else 1
                if max_bits_needed > field["bits"]:
                    raise ValueError(
                        f"Enum field '{field['name']}' needs {max_bits_needed} bits "
                        f"for {len(values)} values, but only {field['bits']} bits allocated"
                    )
        
        # Validate constraint fields
        for field in self.fields:
            min_val = field.get("min")
            max_val = field.get("max")
            
            if min_val is not None and max_val is not None and min_val > max_val:
                raise ValueError(f"Field '{field['name']}' has min ({min_val}) > max ({max_val})")
            
            # Check if constraints fit in allocated bits
            if field["original_type"] in ["uint8", "uint16", "uint32", "uint64"]:
                max_possible = (1 << field["bits"]) - 1
                if max_val is not None and max_val > max_possible:
                    raise ValueError(
                        f"Field '{field['name']}' max value ({max_val}) exceeds "
                        f"maximum for {field['bits']} bits ({max_possible})"
                    )
            elif field["original_type"] in ["int8", "int16", "int32", "int64"]:
                max_possible = (1 << (field["bits"] - 1)) - 1
                min_possible = -(1 << (field["bits"] - 1))
                
                if max_val is not None and max_val > max_possible:
                    raise ValueError(
                        f"Field '{field['name']}' max value ({max_val}) exceeds "
                        f"maximum for signed {field['bits']} bits ({max_possible})"
                    )
                if min_val is not None and min_val < min_possible:
                    raise ValueError(
                        f"Field '{field['name']}' min value ({min_val}) below "
                        f"minimum for signed {field['bits']} bits ({min_possible})"
                    )
    
    def get_schema_summary(self) -> Dict[str, Any]:
        """
        Get summary information about the schema
        
        Returns:
            Dictionary with schema statistics and information
        """
        enum_fields = [f for f in self.fields if f["original_type"] == "enum"]
        constrained_fields = [f for f in self.fields if f.get("min") is not None or f.get("max") is not None]
        
        return {
            "schema_name": self.schema_name,
            "endianness": self.endianness,
            "total_bits": self.total_bits,
            "total_bytes": (self.total_bits + 7) // 8,
            "field_count": len(self.fields),
            "enum_fields": len(enum_fields),
            "constrained_fields": len(constrained_fields),
            "has_validation": bool(self.validation),
            "validation_types": list(self.validation.keys()) if self.validation else []
        }
                    