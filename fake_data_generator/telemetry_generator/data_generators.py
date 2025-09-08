"""
Updated data generators for new schema with enum support and constraints
"""

import random
import string
import struct
import time
from typing import Dict, Any, Union, List, Optional, Tuple

from .types_and_enums import RecordType
from .fault_injector import FaultInjector

class FieldDataGenerator:
    """Updated data generator for various field types with new schema support"""
    _device_id_pool = None
    _pool_size = 40

    @classmethod
    def set_device_pool_size(cls, pool_size: int = 40):
        """Set the device ID pool size and regenerate pool"""
        cls._pool_size = pool_size
        cls._device_id_pool = None  # Reset pool
        cls.initialize_device_id_pool()

    @classmethod
    def initialize_device_id_pool(cls):
        """Initialize finite pool of device IDs"""
        if cls._device_id_pool is not None:
            return  # Already initialized
            
        cls._device_id_pool = []
        chars = string.ascii_uppercase + string.digits
        used_ids = set()
        
        while len(cls._device_id_pool) < cls._pool_size:
            device_id = ''.join(random.choices(chars, k=8))
            if device_id not in used_ids:
                cls._device_id_pool.append(device_id)
                used_ids.add(device_id)
        
        print(f"Generated {len(cls._device_id_pool)} unique device IDs")

    @staticmethod
    def generate_device_id() -> str:
        """Generate device ID from finite pool"""
        if FieldDataGenerator._device_id_pool is None:
            FieldDataGenerator.initialize_device_id_pool()
        
        return random.choice(FieldDataGenerator._device_id_pool)
    # @staticmethod
    # def generate_device_id() -> str:
    #     """
    #     Generate 8-character ASCII device ID
        
    #     Returns:
    #         String containing uppercase letters and digits
    #     """
    #     chars = string.ascii_uppercase + string.digits
    #     return ''.join(random.choices(chars, k=8))
    
    @staticmethod
    def generate_enum_value(field: Dict[str, Any]) -> Union[int, str]:
        """
        Generate enum value from new format with explicit values array
        
        Args:
            field: Field dictionary containing enum values array
            
        Returns:
            Integer index of selected enum value
        """
        values = field.get("values", [])
        if values:
            # Return index (0-based) of randomly selected enum value
            return random.randint(0, len(values) - 1)
        return 0
    
    @staticmethod
    def get_enum_string_value(field: Dict[str, Any], index: int) -> str:
        """
        Get string value of enum by index
        
        Args:
            field: Field dictionary containing enum values array
            index: Enum index to look up
            
        Returns:
            String value corresponding to index, or "UNKNOWN" if not found
        """
        values = field.get("values", [])
        if 0 <= index < len(values):
            return values[index]
        return "UNKNOWN"
    
    @staticmethod
    def generate_value_bits(value_type: int) -> int:
        """
        Generate value_bits based on value_type (adapted for new schema)
        
        Args:
            value_type: Type indicator (0=FLOAT32, 1=UINT64, 2=INT64, 3=BOOL)
            
        Returns:
            Generated value as integer bits
        """
        # New schema: 0=FLOAT32, 1=UINT64, 2=INT64, 3=BOOL
        if value_type == 0:  # FLOAT32
            float_val = random.uniform(-1000, 1000)
            return struct.unpack('I', struct.pack('f', float_val))[0]
        elif value_type == 1:  # UINT64
            return random.randint(0, (1 << 48) - 1)  # Use 48 bits for safety
        elif value_type == 2:  # INT64
            val = random.randint(-(1 << 47), (1 << 47) - 1)
            if val < 0:
                val = val & ((1 << 64) - 1)  # Two's complement
            return val
        elif value_type == 3:  # BOOL
            return 1 if random.random() > 0.5 else 0
        return 0
    
    @staticmethod
    def generate_metric_id() -> int:
        """
        Generate metric ID from new enum values
        TEMPERATURE=0, FREQUENCY=1, POWER=2, UTILIZATION=3, MEMORY_USAGE=4
        
        Returns:
            Metric ID enum index with weighted distribution
        """
        # Weighted distribution for different metrics
        weights = [0.25, 0.2, 0.25, 0.2, 0.1]  # Temperature, Frequency, Power, Utilization, Memory
        choices = [0, 1, 2, 3, 4]
        return random.choices(choices, weights=weights)[0]
    
    @staticmethod
    def generate_unit_code() -> int:
        """
        Generate unit code from new enum values
        C=0, W=1, %=2, MHz=3, GB=4
        
        Returns:
            Unit code enum index
        """
        # Common units: C, W, %, MHz, GB
        return random.randint(0, 4)
    
    @staticmethod
    def generate_scale_1eN() -> int:
        """
        Generate scale factor (-9 to 9) with bias toward zero
        
        Returns:
            Scale factor with most values close to 0, respecting new constraints
        """
        # Most values close to 0, but respect min/max constraints
        if random.random() < 0.6:
            return random.randint(-3, 3)
        else:
            return random.randint(-9, 9)
    
    @staticmethod
    def generate_constrained_value(field: Dict[str, Any]) -> Any:
        """
        Generate value respecting min/max constraints from new schema
        
        Args:
            field: Field dictionary with type, bits, and optional min/max
            
        Returns:
            Generated value within constraints
        """
        field_type = field.get("type", "uint8")
        bits = field.get("bits", 8)
        min_val = field.get("min")
        max_val = field.get("max")
        
        # If explicit min/max provided, use them
        if min_val is not None and max_val is not None:
            if "float" in field_type.lower():
                return random.uniform(min_val, max_val)
            else:
                return random.randint(min_val, max_val)
        
        # Use single constraint if provided
        if min_val is not None:
            if "uint" in field_type.lower():
                max_constraint = min((1 << bits) - 1, 2**63 - 1)
                return random.randint(min_val, max_constraint)
            else:
                max_constraint = min((1 << (bits - 1)) - 1, 2**62 - 1)
                return random.randint(min_val, max_constraint)
        
        if max_val is not None:
            if "uint" in field_type.lower():
                return random.randint(0, max_val)
            else:
                return random.randint(-max_val - 1, max_val)
        
        # Fallback to type-based generation
        return FieldDataGenerator.generate_generic_field_value(field)
    
    @staticmethod
    def generate_generic_field_value(field: Dict[str, Any]) -> Any:
        """
        Generic field value generation based on field type with constraint support
        
        Args:
            field: Field dictionary with type and bit information
            
        Returns:
            Generated value appropriate for the field type
        """
        field_type = field.get("type", "uint8")
        bits = field.get("bits", 8)
        
        # Handle enum types with new values array format
        if field_type == "enum" or field.get("values"):
            return FieldDataGenerator.generate_enum_value(field)
        
        # Handle constrained values
        if field.get("min") is not None or field.get("max") is not None:
            return FieldDataGenerator.generate_constrained_value(field)
        
        # Handle other types
        if "int" in field_type:
            if "uint" in field_type:
                return random.randint(0, min((1 << bits) - 1, 2**63 - 1))
            else:
                max_val = min((1 << (bits - 1)) - 1, 2**62 - 1)
                return random.randint(-max_val - 1, max_val)
        elif "float" in field_type:
            return random.uniform(-1000, 1000)
        elif field_type == "bytes" or "bytes" in field_type:
            length = bits // 8
            return ''.join(random.choices(string.ascii_letters + string.digits, k=length))
        else:
            return random.randint(0, min((1 << bits) - 1, 2**63 - 1))


class FaultAwareRecordDataPopulator:
    """Updated telemetry record data populator with new schema support"""
    
    def __init__(self, schema_processor, fault_injector: Optional[FaultInjector] = None):
        """
        Initialize the data populator
        
        Args:
            schema_processor: Schema processor instance
            fault_injector: Optional fault injector for error simulation
        """
        self.schema_processor = schema_processor
        self.field_generator = FieldDataGenerator()
        self.fault_injector = fault_injector
        
        # Performance caches
        self._field_types_cache = {}
        self._enum_fields_cache = {}
    
    def populate_record_data(
        self, 
        seq_id: int, 
        timestamp: int,
        inject_faults: bool = True
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        """
        Populate record data with optional fault injection
        
        Args:
            seq_id: Sequence identifier
            timestamp: Timestamp in nanoseconds
            inject_faults: Whether to inject faults
            
        Returns:
            Tuple of (data_dict, fault_details)
        """
        print(f"DEBUG: FaultAwareRecordDataPopulator.populate_record_data called with seq_id={seq_id}, inject_faults={inject_faults}")
        
        data = self._generate_clean_data(seq_id, timestamp)
        fault_details = []
        
        # Inject faults if required
        if inject_faults and self.fault_injector:
            # Create temporary record for fault injection
            from .types_and_enums import TelemetryRecord, RecordType
            temp_record = TelemetryRecord(
                record_type=RecordType.UPDATE,
                timestamp=timestamp,
                sequence_id=seq_id,
                data=data
            )
            
            # Apply fault injection
            faulty_record, fault_details = self.fault_injector.inject_faults(temp_record)
            data = faulty_record.data
        
        print(f"DEBUG: FaultAwareRecordDataPopulator returning tuple: dict with {len(data)} keys, fault_details with {len(fault_details)} items")
        return data, fault_details
    
    # def _generate_clean_data(self, seq_id: int, timestamp: int) -> Dict[str, Any]:
    #     """
    #     Generate clean data without faults - updated for new schema
        
    #     Args:
    #         seq_id: Sequence identifier
    #         timestamp: Timestamp in nanoseconds
            
    #     Returns:
    #         Dictionary containing field data
    #     """
    #     data = {}
        
    #     for field in self.schema_processor.fields:
    #         field_name = field["name"]
            
    #         # Handle specific fields from the new schema
    #         if field_name == "schema_version":
    #             data[field_name] = 1  # Version 1
                
    #         elif field_name == "device_id_ascii":
    #             data[field_name] = self.field_generator.generate_device_id()
                
    #         elif field_name == "gpu_index":
    #             # NEW: Respect min/max constraints (0-15)
    #             min_val = field.get("min", 0)
    #             max_val = field.get("max", 15)
    #             data[field_name] = random.randint(min_val, max_val)
                
    #         elif field_name == "seq_no":
    #             data[field_name] = seq_id
                
    #         elif field_name == "timestamp_ns":
    #             data[field_name] = timestamp
                
    #         elif field_name == "scope":
    #             # enum with values: ["DEVICE", "BLOCK", "THREAD"]
    #             scope_value = self.field_generator.generate_enum_value(field)
    #             data[field_name] = scope_value
                
    #         elif field_name == "block_id":
    #             # NEW: Respect constraints and scope dependency
    #             scope_value = data.get("scope", 0)
    #             if scope_value >= 1:  # BLOCK or THREAD
    #                 min_val = field.get("min", 0)
    #                 max_val = field.get("max", 30)
    #                 data[field_name] = random.randint(min_val, max_val)
    #             else:
    #                 data[field_name] = 0xFFFF
                    
    #         elif field_name == "thread_id":
    #             # NEW: Respect constraints and scope dependency
    #             scope_value = data.get("scope", 0)
    #             if scope_value == 2:  # THREAD
    #                 min_val = field.get("min", 0)
    #                 max_val = field.get("max", 1024)
    #                 data[field_name] = random.randint(min_val, max_val)
    #             else:
    #                 data[field_name] = 0xFFFF
                    
    #         elif field_name == "metric_id":
    #             # NEW: Now an enum with specific values
    #             data[field_name] = self.field_generator.generate_metric_id()
                
    #         elif field_name == "value_type":
    #             # enum: ["FLOAT32", "UINT64", "INT64", "BOOL"]
    #             value_type = self.field_generator.generate_enum_value(field)
    #             data[field_name] = value_type
                
    #         elif field_name == "value_bits":
    #             # Depends on value_type
    #             value_type = data.get("value_type", 0)
    #             data[field_name] = self.field_generator.generate_value_bits(value_type)
                
    #         elif field_name == "unit_code":
    #             # NEW: Now an enum with specific values ["C", "W", "%", "MHz", "GB"]
    #             data[field_name] = self.field_generator.generate_unit_code()
                
    #         elif field_name == "scale_1eN":
    #             # NEW: Respect min/max constraints (-9 to 9)
    #             data[field_name] = self.field_generator.generate_scale_1eN()
                
    #         elif field_name == "crc32c":
    #             # Will be calculated during packing
    #             data[field_name] = 0
                
    #         else:
    #             # Other fields - use generic generation with constraint support
    #             data[field_name] = self.field_generator.generate_generic_field_value(field)
        
    #     return data
    # def _generate_clean_data(self, seq_id: int, timestamp: int) -> Dict[str, Any]:
    #     """
    #     Generate clean data without faults - FIXED to actually read schema constraints
        
    #     Args:
    #         seq_id: Sequence identifier
    #         timestamp: Timestamp in nanoseconds
            
    #     Returns:
    #         Dictionary containing field data
    #     """
    #     data = {}
        
    #     for field in self.schema_processor.fields:
    #         field_name = field["name"]
            
    #         # Handle specific fields from the new schema
    #         if field_name == "schema_version":
    #             data[field_name] = 1  # Version 1
                
    #         elif field_name == "device_id_ascii":
    #             data[field_name] = self.field_generator.generate_device_id()
                
    #         elif field_name == "gpu_index":
    #             # FIXED: Actually read constraints from schema
    #             if field.get("min") is not None or field.get("max") is not None:
    #                 data[field_name] = self.field_generator.generate_constrained_value(field)
    #             else:
    #                 # Fallback if no constraints
    #                 data[field_name] = random.randint(0, 15)
                
    #         elif field_name == "seq_no":
    #             data[field_name] = seq_id
                
    #         elif field_name == "timestamp_ns":
    #             data[field_name] = timestamp
                
    #         elif field_name == "scope":
    #             # FIXED: Use schema-based enum generation
    #             if field.get("values") or field.get("type") == "enum":
    #                 data[field_name] = self.field_generator.generate_enum_value(field)
    #             else:
    #                 data[field_name] = random.randint(0, 2)  # fallback
                
    #         elif field_name == "block_id":
    #             # FIXED: Read constraints from schema + scope dependency
    #             scope_value = data.get("scope", 0)
    #             if scope_value >= 1:  # BLOCK or THREAD
    #                 if field.get("min") is not None or field.get("max") is not None:
    #                     data[field_name] = self.field_generator.generate_constrained_value(field)
    #                 else:
    #                     data[field_name] = random.randint(0, 65535)  # fallback
    #             else:
    #                 data[field_name] = 0xFFFF
                    
    #         elif field_name == "thread_id":
    #             # FIXED: Read constraints from schema + scope dependency
    #             scope_value = data.get("scope", 0)
    #             if scope_value == 2:  # THREAD
    #                 if field.get("min") is not None or field.get("max") is not None:
    #                     data[field_name] = self.field_generator.generate_constrained_value(field)
    #                 else:
    #                     data[field_name] = random.randint(0, 1024)  # fallback
    #             else:
    #                 data[field_name] = 0xFFFF
                    
    #         elif field_name == "metric_id":
    #             # FIXED: Use schema-based enum generation
    #             if field.get("values") or field.get("type") == "enum":
    #                 data[field_name] = self.field_generator.generate_enum_value(field)
    #             else:
    #                 # Fallback to old method if not enum in schema
    #                 data[field_name] = self.field_generator.generate_metric_id()
                
    #         elif field_name == "value_type":
    #             # FIXED: Use schema-based enum generation
    #             if field.get("values") or field.get("type") == "enum":
    #                 data[field_name] = self.field_generator.generate_enum_value(field)
    #             else:
    #                 data[field_name] = random.randint(0, 3)  # fallback
                
    #         elif field_name == "value_bits":
    #             # Depends on value_type
    #             value_type = data.get("value_type", 0)
    #             data[field_name] = self.field_generator.generate_value_bits(value_type)
                
    #         elif field_name == "unit_code":
    #             # FIXED: Use schema-based enum generation
    #             if field.get("values") or field.get("type") == "enum":
    #                 data[field_name] = self.field_generator.generate_enum_value(field)
    #             else:
    #                 # Fallback to old method if not enum in schema
    #                 data[field_name] = self.field_generator.generate_unit_code()
                
    #         elif field_name == "scale_1eN":
    #             # FIXED: Read constraints from schema
    #             if field.get("min") is not None or field.get("max") is not None:
    #                 data[field_name] = self.field_generator.generate_constrained_value(field)
    #             else:
    #                 # Fallback
    #                 data[field_name] = self.field_generator.generate_scale_1eN()
                
    #         elif field_name == "crc32c":
    #             # Will be calculated during packing
    #             data[field_name] = 0
                
    #         else:
    #             # FIXED: Use generic generation that respects all schema properties
    #             data[field_name] = self.field_generator.generate_generic_field_value(field)
        
    #     return data
    def _generate_clean_data(self, seq_id: int, timestamp: int) -> Dict[str, Any]:
        """
        Generate clean data - TRULY reading ALL values from schema
        """
        data = {}
        
        for field in self.schema_processor.fields:
            field_name = field["name"]
            
            # Handle specific fields from the new schema
            if field_name == "schema_version":
                data[field_name] = 1  # Version 1
                
            elif field_name == "device_id_ascii":
                data[field_name] = self.field_generator.generate_device_id()
                
            elif field_name == "gpu_index":
                # Read constraints directly from schema - no hardcoded values
                data[field_name] = self.field_generator.generate_constrained_value(field)
                
            elif field_name == "seq_no":
                data[field_name] = seq_id
                
            elif field_name == "timestamp_ns":
                data[field_name] = timestamp
                
            elif field_name == "scope":
                # Use schema-based enum generation
                data[field_name] = self.field_generator.generate_enum_value(field)
                
            elif field_name == "block_id":
                # GPU hierarchy: block_id relevant only for BLOCK and THREAD scopes
                scope_value = data.get("scope", 0)
                if scope_value >= 1:  # BLOCK or THREAD
                    # Read min/max from schema - NO hardcoded values
                    data[field_name] = self.field_generator.generate_constrained_value(field)
                else:
                    # data[field_name] = 0xFFFF  # N/A for DEVICE scope
                    data[field_name] = field.get("na_value", 0xFFFF)

            elif field_name == "thread_id":
                # GPU hierarchy: thread_id relevant only for THREAD scope
                scope_value = data.get("scope", 0)
                if scope_value == 2:  # THREAD
                    # Read min/max from schema - NO hardcoded values
                    data[field_name] = self.field_generator.generate_constrained_value(field)
                else:
                    # data[field_name] = 0xFFFF  # N/A for DEVICE and BLOCK scopes
                    data[field_name] = field.get("na_value", 0xFFFF)

            elif field_name == "metric_id":
                # Use schema-based enum generation
                data[field_name] = self.field_generator.generate_enum_value(field)
                
            elif field_name == "value_type":
                # Use schema-based enum generation
                data[field_name] = self.field_generator.generate_enum_value(field)
                
            elif field_name == "value_bits":
                # Depends on value_type
                value_type = data.get("value_type", 0)
                data[field_name] = self.field_generator.generate_value_bits(value_type)
                
            elif field_name == "unit_code":
                # Use schema-based enum generation
                data[field_name] = self.field_generator.generate_enum_value(field)
                
            elif field_name == "scale_1eN":
                # Read constraints directly from schema
                data[field_name] = self.field_generator.generate_constrained_value(field)
                
            elif field_name == "crc32c":
                # Will be calculated during packing
                data[field_name] = 0
                
            else:
                # Generic generation that respects ALL schema properties
                data[field_name] = self.field_generator.generate_generic_field_value(field)
        
        return data
    def enable_fault_injection(self, fault_injector: FaultInjector):
        """
        Enable fault injection mechanism
        
        Args:
            fault_injector: Fault injector instance to use
        """
        self.fault_injector = fault_injector
    
    def disable_fault_injection(self):
        """Disable fault injection mechanism"""
        self.fault_injector = None
    
    def get_fault_statistics(self) -> Optional[Dict[str, Any]]:
        """
        Get fault injection statistics
        
        Returns:
            Statistics dictionary or None if no fault injector
        """
        if self.fault_injector:
            return self.fault_injector.get_statistics()
        return None


# Backwards compatibility - maintain original class name
class RecordDataPopulator(FaultAwareRecordDataPopulator):
    """Alias for backwards compatibility - NOW ALSO RETURNS TUPLE"""
    
    def __init__(self, schema_processor):
        """
        Initialize with no fault injection for backwards compatibility
        
        Args:
            schema_processor: Schema processor instance
        """
        super().__init__(schema_processor, None)
    
    def populate_record_data(self, seq_id: int, timestamp: int, inject_faults: bool = False, fault_config: dict = None) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        """
        UPDATED: Now returns tuple like FaultAwareRecordDataPopulator for consistency
        
        Args:
            seq_id: Sequence identifier
            timestamp: Timestamp in nanoseconds
            inject_faults: Ignored for backwards compatibility
            fault_config: Ignored for backwards compatibility
            
        Returns:
            Tuple of (data_dict, fault_details) - fault_details will always be empty
        """
        print(f"DEBUG: RecordDataPopulator.populate_record_data called with seq_id={seq_id}, inject_faults={inject_faults}")
        
        # Always call with inject_faults=False to maintain backwards compatibility
        data, fault_details = super().populate_record_data(seq_id, timestamp, inject_faults=False)
        
        print(f"DEBUG: RecordDataPopulator returning tuple: dict with {len(data)} keys, fault_details with {len(fault_details)} items")
        return data, fault_details  # Now returns tuple consistently


# NEW: Enhanced populator that wraps the old interface but supports both modes
class UniversalRecordDataPopulator:
    """Universal populator that can handle both old and new interfaces"""
    
    def __init__(self, schema_processor, fault_injector: Optional[FaultInjector] = None):
        """
        Initialize universal populator
        
        Args:
            schema_processor: Schema processor instance
            fault_injector: Optional fault injector
        """
        self.fault_aware_populator = FaultAwareRecordDataPopulator(schema_processor, fault_injector)
        self.clean_populator = RecordDataPopulator(schema_processor)
    
    def populate_record_data_legacy(self, seq_id: int, timestamp: int) -> Dict[str, Any]:
        """
        Legacy interface - returns single dict
        
        Args:
            seq_id: Sequence identifier
            timestamp: Timestamp in nanoseconds
            
        Returns:
            Data dictionary only
        """
        data, _ = self.clean_populator.populate_record_data(seq_id, timestamp)
        return data
    
    def populate_record_data_enhanced(
        self, 
        seq_id: int, 
        timestamp: int, 
        inject_faults: bool = True
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        """
        Enhanced interface - returns tuple with fault details
        
        Args:
            seq_id: Sequence identifier
            timestamp: Timestamp in nanoseconds
            inject_faults: Whether to inject faults
            
        Returns:
            Tuple of (data_dict, fault_details)
        """
        return self.fault_aware_populator.populate_record_data(seq_id, timestamp, inject_faults)
    
    def populate_record_data(self, seq_id: int, timestamp: int, enhanced: bool = False, inject_faults: bool = True) -> Union[Dict[str, Any], Tuple[Dict[str, Any], List[Dict[str, Any]]]]:
        """
        Flexible interface that can return either format
        
        Args:
            seq_id: Sequence identifier
            timestamp: Timestamp in nanoseconds
            enhanced: If True, returns tuple. If False, returns single dict
            inject_faults: Whether to inject faults (only used if enhanced=True)
            
        Returns:
            Either Dict[str, Any] or Tuple[Dict[str, Any], List[Dict[str, Any]]]
        """
        if enhanced:
            return self.populate_record_data_enhanced(seq_id, timestamp, inject_faults)
        else:
            return self.populate_record_data_legacy(seq_id, timestamp)


# Factory functions for different scenarios - updated for new schema
def create_clean_populator(schema_processor) -> RecordDataPopulator:
    """
    Create populator without faults
    
    Args:
        schema_processor: Schema processor instance
        
    Returns:
        Clean data populator
    """
    return RecordDataPopulator(schema_processor)

def create_development_populator(schema_processor, logger=None) -> FaultAwareRecordDataPopulator:
    """
    Create populator with light faults for development
    
    Args:
        schema_processor: Schema processor instance
        logger: Optional logger instance
        
    Returns:
        Development populator with light fault injection
    """
    from .fault_injector import create_development_fault_injector
    fault_injector = create_development_fault_injector(schema_processor, logger)
    return FaultAwareRecordDataPopulator(schema_processor, fault_injector)

def create_testing_populator(schema_processor, logger=None) -> FaultAwareRecordDataPopulator:
    """
    Create populator with diverse faults for testing
    
    Args:
        schema_processor: Schema processor instance
        logger: Optional logger instance
        
    Returns:
        Testing populator with diverse fault injection
    """
    from .fault_injector import create_testing_fault_injector
    fault_injector = create_testing_fault_injector(schema_processor, logger)
    return FaultAwareRecordDataPopulator(schema_processor, fault_injector)

def create_stress_populator(schema_processor, logger=None) -> FaultAwareRecordDataPopulator:
    """
    Create populator with many faults for stress testing
    
    Args:
        schema_processor: Schema processor instance
        logger: Optional logger instance
        
    Returns:
        Stress populator with high fault injection rate
    """
    from .fault_injector import create_stress_fault_injector
    fault_injector = create_stress_fault_injector(schema_processor, logger)
    return FaultAwareRecordDataPopulator(schema_processor, fault_injector)

def create_universal_populator(schema_processor, fault_injector: Optional[FaultInjector] = None) -> UniversalRecordDataPopulator:
    """
    Create universal populator that supports both interfaces
    
    Args:
        schema_processor: Schema processor instance
        fault_injector: Optional fault injector
        
    Returns:
        Universal populator supporting both legacy and enhanced interfaces
    """
    return UniversalRecordDataPopulator(schema_processor, fault_injector)
