"""
Fully generic telemetry data generator - works with ANY schema
"""

import random
import string
import struct
import time
from typing import Dict, Any, Union, List, Optional, Tuple

from .types_and_enums import RecordType
from .fault_injector import FaultInjector


class FieldDataGenerator:
    """100% generic field generator for any telemetry schema"""
    
    _id_pools = {}  # Separate pool per field type
    _pool_size = 40

    @staticmethod
    def generate_field_value(field: Dict[str, Any], context: Dict[str, Any] = None) -> Any:
        """
        Generate value for ANY field based purely on schema definition
        
        Args:
            field: Field definition from schema
            context: Optional context with other field values for dependencies
            
        Returns:
            Generated value appropriate for the field
        """

        field_name = field.get("name", "").lower()
        field_type = field.get("type", "")
        bits = field.get("bits", 8)
        
        # 1. Const values - highest priority
        if "const" in field:
            return field["const"]
        
        original_info = field.get("original_info", {})
        if "const" in original_info:
            return original_info["const"]
        
        
        if "na_conditions" in field and context:
            na_cond = field.get("na_conditions")
            if na_cond and "field" in na_cond:
                condition_field = na_cond["field"]
                condition_values = na_cond.get("values", [])
                if condition_field in context and context[condition_field] in condition_values:
                    return field.get("na_value", 0xFFFF)
        # 2. Min/max constraints
        min_val = field.get("min")
        max_val = field.get("max")
        if min_val is not None and max_val is not None:
            if "int" in field_type:
                return random.randint(min_val, max_val)
            elif "float" in field_type:
                return round(random.uniform(min_val, max_val), 2)
        
        # 3. Dependencies
        if "depends_on" in field.get("interpret", {}):
            depends_on = field["interpret"]["depends_on"]
            if context and depends_on in context:
                return FieldDataGenerator._generate_dependent_value(field, context[depends_on])
        
        # 4. Reserved fields (semantic pattern)
        if "reserved" in field_name:
            return 0
        
        # 5. Enums
        if field.get("values") or field.get("enum"):
            values = field.get("values", [])
            if not values and field.get("enum"):
                values = list(field["enum"].values())
            return random.randint(0, len(values) - 1) if values else 0
        
        # 6. Bytes/ASCII fields
        if field_type == "bytes" or "bytes" in field_type:
            length = bits // 8
            return FieldDataGenerator._generate_id_string(field_name, length)
        
        # 7. Bitfield
        if field_type == "bitfield" or field.get("original_type") == "bitfield":
            max_val = (1 << bits) - 1
            return random.randint(0, min(max_val, 65535))
        
        # 8. CRC fields
        if "crc" in field_name:
            return 0
        
        # 9. Float types
        if "float" in field_type:
            return round(random.uniform(0, 100), 2)
        
        # 10. Integer types - use constraints from schema
        if "uint" in field_type:
            max_constraint = (1 << bits) - 1
            return random.randint(0, min(max_constraint, 1000000))
        elif "int" in field_type:
            max_constraint = (1 << (bits - 1)) - 1
            return random.randint(-max_constraint, max_constraint)
        
        # 11. Default
        return random.randint(0, min(255, (1 << bits) - 1))
    
    @staticmethod
    def _generate_dependent_value(field: Dict[str, Any], dependency_value: Any) -> Any:
        """Generate values with dependencies"""
        field_name = field.get("name", "").lower()
        
        # Common pattern: value_bits depends on value_type
        if "value" in field_name and "bits" in field_name:
            if dependency_value == 0:  # Likely FLOAT
                float_val = random.uniform(-1000, 1000)
                return struct.unpack('I', struct.pack('f', float_val))[0]
            elif dependency_value == 1:  # Likely UINT
                return random.randint(0, 1000000)
            elif dependency_value == 2:  # Likely INT
                return random.randint(-500000, 500000)
            elif dependency_value == 3:  # Likely BOOL
                return random.randint(0, 1)
        
        # Fallback
        return FieldDataGenerator.generate_field_value(field)
    
    @staticmethod
    def _generate_id_string(field_name: str, length: int) -> str:
        """Generate ID string with caching per field type"""
        # Use pool if available for this field type
        if field_name not in FieldDataGenerator._id_pools:
            FieldDataGenerator._id_pools[field_name] = []
            chars = string.ascii_uppercase + string.digits
            for _ in range(FieldDataGenerator._pool_size):
                FieldDataGenerator._id_pools[field_name].append(
                    ''.join(random.choices(chars, k=length))
                )
        
        return random.choice(FieldDataGenerator._id_pools[field_name])
    
    # Backward compatibility aliases
    @staticmethod
    def generate_constrained_value(field: Dict[str, Any]) -> Any:
        return FieldDataGenerator.generate_field_value(field)
    
    @staticmethod
    def generate_enum_value(field: Dict[str, Any]) -> int:
        return FieldDataGenerator.generate_field_value(field)
    
    @staticmethod
    def generate_value_bits(value_type: int) -> int:
        return FieldDataGenerator._generate_dependent_value(
            {"name": "value_bits"}, value_type
        )
    
    @staticmethod
    def generate_generic_field_value(field: Dict[str, Any]) -> Any:
        return FieldDataGenerator.generate_field_value(field)
    
    @staticmethod
    def generate_device_id() -> str:
        # 8 chars by default for backward compat
        return FieldDataGenerator._generate_id_string("device_id", 8)


class FaultAwareRecordDataPopulator:
    """100% generic record populator for any schema"""
    
    def __init__(self, schema_processor, fault_injector: Optional[FaultInjector] = None):
        self.schema_processor = schema_processor
        self.field_generator = FieldDataGenerator()
        self.fault_injector = fault_injector
    
    def populate_record_data(
        self, 
        seq_id: int, 
        timestamp: int,
        inject_faults: bool = True
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        """Populate record data for any schema"""
        data = self._generate_clean_data(seq_id, timestamp)
        fault_details = []
        
        if inject_faults and self.fault_injector:
            from .types_and_enums import TelemetryRecord, RecordType
            temp_record = TelemetryRecord(
                record_type=RecordType.UPDATE,
                timestamp=timestamp,
                sequence_id=seq_id,
                data=data
            )
            faulty_record, fault_details = self.fault_injector.inject_faults(temp_record)
            data = faulty_record.data
        
        return data, fault_details
    
    def _generate_clean_data(self, seq_id: int, timestamp: int) -> Dict[str, Any]:
        """Generate data in 100% generic way"""
        data = {}
        
        # Pass 1: Generate all fields
        for field in self.schema_processor.fields:
            field_name = field["name"]
            data[field_name] = self.field_generator.generate_field_value(field, data)
        
        # Pass 2: Override semantic fields (sequence, timestamp)
        for field in self.schema_processor.fields:
            field_name = field["name"].lower()
            
            # Sequence fields
            if any(pattern in field_name for pattern in ["seq", "sequence"]):
                data[field["name"]] = seq_id
            
            # Timestamp fields
            elif "timestamp" in field_name or "time" in field_name:
                if "const" not in field:  # Don't override const values
                    data[field["name"]] = timestamp
        
        # Pass 3: Resolve dependencies
        for field in self.schema_processor.fields:
            if "depends_on" in field.get("interpret", {}):
                field_name = field["name"]
                data[field_name] = self.field_generator.generate_field_value(field, data)
        
        return data
    
    def enable_fault_injection(self, fault_injector: FaultInjector):
        self.fault_injector = fault_injector
    
    def disable_fault_injection(self):
        self.fault_injector = None
    
    def get_fault_statistics(self) -> Optional[Dict[str, Any]]:
        if self.fault_injector:
            return self.fault_injector.get_statistics()
        return None


# Backward compatibility aliases
class FaultAwareRecordDataPopulator(FaultAwareRecordDataPopulator):
    """Alias for backward compatibility"""
    pass

class RecordDataPopulator(FaultAwareRecordDataPopulator):
    """Alias for backward compatibility"""
    
    def __init__(self, schema_processor):
        super().__init__(schema_processor, None)
    
    def populate_record_data(self, seq_id: int, timestamp: int, inject_faults: bool = False, fault_config: dict = None) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        return super().populate_record_data(seq_id, timestamp, inject_faults=False)


# Keep old class names as aliases
FieldDataGenerator = FieldDataGenerator
GPUGenericFieldGenerator = FieldDataGenerator


# Factory functions
def create_clean_populator(schema_processor):
    return RecordDataPopulator(schema_processor)

def create_development_populator(schema_processor, logger=None):
    from .fault_injector import create_development_fault_injector
    fault_injector = create_development_fault_injector(schema_processor, logger)
    return FaultAwareRecordDataPopulator(schema_processor, fault_injector)

def create_testing_populator(schema_processor, logger=None):
    from .fault_injector import create_testing_fault_injector
    fault_injector = create_testing_fault_injector(schema_processor, logger)
    return FaultAwareRecordDataPopulator(schema_processor, fault_injector)

def create_stress_populator(schema_processor, logger=None):
    from .fault_injector import create_stress_fault_injector
    fault_injector = create_stress_fault_injector(schema_processor, logger)
    return FaultAwareRecordDataPopulator(schema_processor, fault_injector)
