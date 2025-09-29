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
class GPUGenericFieldGenerator:
    """Generic field generator for GPU telemetry schemas"""
    
    _device_id_pool = None
    _pool_size = 40

    @classmethod
    def initialize_device_id_pool(cls):
        if cls._device_id_pool is not None:
            return
        cls._device_id_pool = []
        chars = string.ascii_uppercase + string.digits
        used_ids = set()
        while len(cls._device_id_pool) < cls._pool_size:
            device_id = ''.join(random.choices(chars, k=8))
            if device_id not in used_ids:
                cls._device_id_pool.append(device_id)
                used_ids.add(device_id)

    @staticmethod
    def generate_device_id() -> str:
        if GPUGenericFieldGenerator._device_id_pool is None:
            GPUGenericFieldGenerator.initialize_device_id_pool()
        return random.choice(GPUGenericFieldGenerator._device_id_pool)

    
    @staticmethod
    def generate_field_value(field: Dict[str, Any], context: Dict[str, Any] = None) -> Any:
        field_name = field.get("name", "").lower()
        field_type = field.get("type", "")
        bits = field.get("bits", 8)
        
        # 1. בדיקת const בכל המקומות האפשריים
        if "const" in field:
            return field["const"]
        
        original_info = field.get("original_info", {})
        if "const" in original_info:
            return original_info["const"]
        
        # 2. בדיקת min/max constraints (חשוב - לפני כל השאר!)
        min_val = field.get("min")
        max_val = field.get("max")
        if min_val is not None and max_val is not None:
            if "int" in field_type:
                return random.randint(min_val, max_val)
            elif "float" in field_type:
                return round(random.uniform(min_val, max_val), 2)
        
        # 3. value_bits עם תלות ב-value_type
        if "value_bits" in field_name and context:
            value_type = context.get("value_type", 0)
            if value_type == 0:  # FLOAT32
                float_val = random.uniform(-1000, 1000)
                return struct.unpack('I', struct.pack('f', float_val))[0]
            elif value_type == 1:  # UINT64
                return random.randint(0, 1000000)
            elif value_type == 2:  # INT64
                return random.randint(-500000, 500000)
            elif value_type == 3:  # BOOL
                return random.randint(0, 1)
        
        # 4. Reserved fields
        if "reserved" in field_name:
            return 0
        
        # 5. Enum fields
        if field.get("values") or field.get("enum"):
            values = field.get("values", [])
            if not values and field.get("enum"):
                values = list(field["enum"].values())
            return random.randint(0, len(values) - 1) if values else 0
        
        # 6. Device ID - גודל משתנה לפי bits
        if "device_id" in field_name:
            length = bits // 8
            chars = string.ascii_uppercase + string.digits
            return ''.join(random.choices(chars, k=length))
        
        # 7. Memory location עם nullable
        if "memory" in field_name and "location" in field_name:
            if field.get("nullable") and random.random() < 0.3:
                return 0
            return random.randint(0x10000000, 0x7FFFFFFF)
        
        # 8. Error count
        if "error" in field_name and "count" in field_name:
            return random.randint(1, 100)
        
        # 9. Signature/code
        if "signature" in field_name or "error_code" in field_name:
            return random.randint(0x1000, 0xFFFF)
        
        # 10. Bitfield
        if field_type == "bitfield" or field.get("original_type") == "bitfield":
            max_val = (1 << bits) - 1
            return random.randint(0, min(max_val, 65535))
        
        # 11. GPU index
        if "gpu_index" in field_name:
            return random.randint(0, 15)
        
        # 12. CRC
        if "crc" in field_name:
            return 0
        
        # 13. Float types
        if "float" in field_type:
            return round(random.uniform(0, 100), 2)
        
        # 14. Integer types - ברירת מחדל
        if "uint" in field_type:
            max_val = min((1 << bits) - 1, 1000000)
            return random.randint(0, max_val)
        elif "int" in field_type:
            max_val = min((1 << (bits-1)) - 1, 500000)
            return random.randint(-max_val, max_val)
        
        # 15. ברירת מחדל כללית
        return random.randint(0, 255)
       
    @staticmethod
    def generate_constrained_value(field: Dict[str, Any]) -> Any:
        """Generate value respecting min/max constraints"""
        field_type = field.get("type", "uint8")
        bits = field.get("bits", 8)
        min_val = field.get("min")
        max_val = field.get("max")
        
        # If explicit min/max provided, use them
        if min_val is not None and max_val is not None:
            return random.randint(min_val, max_val)
        
        # Use single constraint if provided
        if min_val is not None:
            max_constraint = min((1 << bits) - 1, 1000000)
            return random.randint(min_val, max_constraint)
        
        if max_val is not None:
            return random.randint(0, max_val)
        
        # Fallback to field value generation
        return GPUGenericFieldGenerator.generate_field_value(field)
    
    @staticmethod
    def generate_enum_value(field: Dict[str, Any]) -> int:
        """Generate enum value from values array"""
        values = field.get("values", [])
        return random.randint(0, len(values) - 1) if values else 0
    
    @staticmethod
    def generate_value_bits(value_type: int) -> int:
        """Generate value_bits based on value_type"""
        if value_type == 0:  # FLOAT32
            float_val = random.uniform(-1000, 1000)
            return struct.unpack('I', struct.pack('f', float_val))[0]
        elif value_type == 1:  # UINT64
            return random.randint(0, 1000000)
        elif value_type == 2:  # INT64
            return random.randint(-500000, 500000)
        elif value_type == 3:  # BOOL
            return random.randint(0, 1)
        else:
            return random.randint(0, 1000)
    
    @staticmethod
    def generate_generic_field_value(field: Dict[str, Any]) -> Any:
        """Alias for generate_field_value for backwards compatibility"""
        return GPUGenericFieldGenerator.generate_field_value(field)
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
        # self.field_generator = FieldDataGenerator()
        self.field_generator = GPUGenericFieldGenerator()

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
       

    def _generate_clean_data(self, seq_id: int, timestamp: int) -> Dict[str, Any]:
        """Generate data using generic approach"""
        data = {}
        
        # First pass: generate all fields generically
        for field in self.schema_processor.fields:
            field_name = field["name"]
            data[field_name] = self.field_generator.generate_field_value(field, data)
        
        # Second pass: override sequence and timestamp fields  
        for field in self.schema_processor.fields:
            field_name = field["name"].lower()
            
            if "seq" in field_name:
                data[field["name"]] = seq_id
            elif "timestamp" in field_name:
                data[field["name"]] = timestamp
        
        # Third pass: resolve dependencies
        for field in self.schema_processor.fields:
            if "depends_on" in field.get("interpret", {}):
                field_name = field["name"]
                data[field_name] = self.field_generator.generate_field_value(field, data)
        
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
