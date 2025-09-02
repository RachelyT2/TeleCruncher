
# """
# Specific data generators for different fields -  with Fault Injection support
# """

# import random
# import string
# import struct
# import time
# from typing import Dict, Any, Union, List, Optional, Tuple

# from .types_and_enums import RecordType
# from .fault_injector import FaultInjector

# class FieldDataGenerator:
#     """Data generator for various field types"""
    
#     @staticmethod
#     def generate_device_id() -> str:
#         """
#         Generate 8-character ASCII device ID
        
#         Returns:
#             String containing uppercase letters and digits
#         """
#         chars = string.ascii_uppercase + string.digits
#         return ''.join(random.choices(chars, k=8))
    
#     @staticmethod
#     def generate_enum_value(field: Dict[str, Any]) -> Union[int, str]:
#         """
#         Generate enum value from new format
        
#         Args:
#             field: Field dictionary containing enum mapping
            
#         Returns:
#             Integer index of selected enum value
#         """
#         enum_map = field.get("enum", {})
#         if enum_map:
#             # In new format, keys are numbers as strings and values are strings
#             keys = list(enum_map.keys())
#             if keys:
#                 key = random.choice(keys)
#                 return int(key)  # Return the index as number
#         return 0
    
#     @staticmethod
#     def get_enum_string_value(field: Dict[str, Any], index: int) -> str:
#         """
#         Get string value of enum by index
        
#         Args:
#             field: Field dictionary containing enum mapping
#             index: Enum index to look up
            
#         Returns:
#             String value corresponding to index, or "UNKNOWN" if not found
#         """
#         enum_map = field.get("enum", {})
#         return enum_map.get(str(index), "UNKNOWN")
    
#     @staticmethod
#     def generate_value_bits(value_type: int) -> int:
#         """
#         Generate value_bits based on value_type (adapted for new schema)
        
#         Args:
#             value_type: Type indicator (0=FLOAT32, 1=UINT64, 2=INT64, 3=BOOL)
            
#         Returns:
#             Generated value as integer bits
#         """
#         # In new schema: 0=FLOAT32, 1=UINT64, 2=INT64, 3=BOOL
#         if value_type == 0:  # FLOAT32
#             float_val = random.uniform(-1000, 1000)
#             return struct.unpack('I', struct.pack('f', float_val))[0]
#         elif value_type == 1:  # UINT64
#             return random.randint(0, (1 << 48) - 1)  # Use 48 bits for safety
#         elif value_type == 2:  # INT64
#             val = random.randint(-(1 << 47), (1 << 47) - 1)
#             if val < 0:
#                 val = val & ((1 << 64) - 1)  # Two's complement
#             return val
#         elif value_type == 3:  # BOOL
#             return 1 if random.random() > 0.5 else 0
#         return 0
    
#     @staticmethod
#     def generate_metric_id() -> int:
#         """
#         Generate metric ID (1-65535) with weighted distribution
        
#         Returns:
#             Metric ID with higher probability for common metrics (1-100)
#         """
#         # Higher weight for common metrics (1-100)
#         if random.random() < 0.7:
#             return random.randint(1, 100)
#         else:
#             return random.randint(101, 1000)
    
#     @staticmethod
#     def generate_unit_code() -> int:
#         """
#         Generate unit code with preference for common units
        
#         Returns:
#             Unit code (0=none, 1=celsius, 2=watts, 3=percent, 4=MHz, etc.)
#         """
#         # Common units: 0=none, 1=celsius, 2=watts, 3=percent, 4=MHz, etc.
#         common_units = [0, 1, 2, 3, 4, 5, 10, 11, 12]
#         if random.random() < 0.8:
#             return random.choice(common_units)
#         else:
#             return random.randint(0, 255)
    
#     @staticmethod
#     def generate_scale_1eN() -> int:
#         """
#         Generate scale factor (-9 to 9) with bias toward zero
        
#         Returns:
#             Scale factor with most values close to 0
#         """
#         # Most values close to 0
#         if random.random() < 0.6:
#             return random.randint(-3, 3)
#         else:
#             return random.randint(-9, 9)
    
#     @staticmethod
#     def generate_generic_field_value(field: Dict[str, Any]) -> Any:
#         """
#         Generic field value generation based on field type
        
#         Args:
#             field: Field dictionary with type and bit information
            
#         Returns:
#             Generated value appropriate for the field type
#         """
#         field_type = field.get("original_type", field["type"])
#         bits = field["bits"]
        
#         if field_type == "enum":
#             return FieldDataGenerator.generate_enum_value(field)
#         elif "int" in field_type:
#             if "uint" in field_type:
#                 return random.randint(0, min((1 << bits) - 1, 2**63 - 1))
#             else:
#                 max_val = min((1 << (bits - 1)) - 1, 2**62 - 1)
#                 return random.randint(-max_val - 1, max_val)
#         elif "float" in field_type:
#             return random.uniform(-1000, 1000)
#         elif field_type == "bytes" or "bytes" in field_type:
#             length = bits // 8
#             return ''.join(random.choices(string.ascii_letters + string.digits, k=length))
#         else:
#             return random.randint(0, min((1 << bits) - 1, 2**63 - 1))


# class FaultAwareRecordDataPopulator:
#     """Telemetry record data populator with Fault Injection support"""
    
#     def __init__(self, schema_processor, fault_injector: Optional[FaultInjector] = None):
#         """
#         Initialize the data populator
        
#         Args:
#             schema_processor: Schema processor instance
#             fault_injector: Optional fault injector for error simulation
#         """
#         self.schema_processor = schema_processor
#         self.field_generator = FieldDataGenerator()
#         self.fault_injector = fault_injector
        
#         # Performance caches
#         self._field_types_cache = {}
#         self._enum_fields_cache = {}
    
#     def populate_record_data(
#         self, 
#         seq_id: int, 
#         timestamp: int,
#         inject_faults: bool = True
#     ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
#         """
#         Populate record data with optional fault injection
        
#         Args:
#             seq_id: Sequence identifier
#             timestamp: Timestamp in nanoseconds
#             inject_faults: Whether to inject faults
            
#         Returns:
#             Tuple of (data_dict, fault_details)
#         """
#         data = self._generate_clean_data(seq_id, timestamp)
#         fault_details = []
        
#         # Inject faults if required
#         if inject_faults and self.fault_injector:
#             # Create temporary record for fault injection
#             from .types_and_enums import TelemetryRecord, RecordType
#             temp_record = TelemetryRecord(
#                 record_type=RecordType.UPDATE,
#                 timestamp=timestamp,
#                 sequence_id=seq_id,
#                 data=data
#             )
            
#             # Apply fault injection
#             faulty_record, fault_details = self.fault_injector.inject_faults(temp_record)
#             data = faulty_record.data
        
#         return data, fault_details
    
#     def _generate_clean_data(self, seq_id: int, timestamp: int) -> Dict[str, Any]:
#         """
#         Generate clean data without faults
        
#         Args:
#             seq_id: Sequence identifier
#             timestamp: Timestamp in nanoseconds
            
#         Returns:
#             Dictionary containing field data
#         """
#         data = {}
        
#         for field in self.schema_processor.fields:
#             field_name = field["name"]
            
#             # Handle specific fields from the new schema
#             if field_name == "schema_version":
#                 data[field_name] = 1  # Version 1
                
#             elif field_name == "device_id_ascii":
#                 data[field_name] = self.field_generator.generate_device_id()
                
#             elif field_name == "gpu_index":
#                 # GPU index 0-7 typically, up to 255 at most
#                 data[field_name] = random.randint(0, min(7, (1 << field["bits"]) - 1))
                
#             elif field_name == "seq_no":
#                 data[field_name] = seq_id
                
#             elif field_name == "timestamp_ns":
#                 data[field_name] = timestamp
                
#             elif field_name == "scope":
#                 # enum: 0=DEVICE, 1=BLOCK, 2=THREAD
#                 scope_value = self.field_generator.generate_enum_value(field)
#                 data[field_name] = scope_value
                
#             elif field_name == "block_id":
#                 # 0xFFFF if not relevant, otherwise 0-2047
#                 if data.get("scope", 0) >= 1:  # BLOCK or THREAD
#                     data[field_name] = random.randint(0, min(2047, (1 << field["bits"]) - 2))
#                 else:
#                     data[field_name] = 0xFFFF
                    
#             elif field_name == "thread_id":
#                 # 0xFFFF if not relevant, otherwise 0-1023
#                 if data.get("scope", 0) == 2:  # THREAD
#                     data[field_name] = random.randint(0, min(1023, (1 << field["bits"]) - 2))
#                 else:
#                     data[field_name] = 0xFFFF
                    
#             elif field_name == "metric_id":
#                 data[field_name] = self.field_generator.generate_metric_id()
                
#             elif field_name == "value_type":
#                 # enum: 0=FLOAT32, 1=UINT64, 2=INT64, 3=BOOL
#                 value_type = self.field_generator.generate_enum_value(field)
#                 data[field_name] = value_type
                
#             elif field_name == "value_bits":
#                 # Depends on value_type
#                 value_type = data.get("value_type", 0)
#                 data[field_name] = self.field_generator.generate_value_bits(value_type)
                
#             elif field_name == "unit_code":
#                 data[field_name] = self.field_generator.generate_unit_code()
                
#             elif field_name == "scale_1eN":
#                 data[field_name] = self.field_generator.generate_scale_1eN()
                
#             elif field_name == "crc32c":
#                 # Will be calculated during packing
#                 data[field_name] = 0
                
#             else:
#                 # Other fields - generic generation
#                 data[field_name] = self.field_generator.generate_generic_field_value(field)
        
#         return data
    
#     def enable_fault_injection(self, fault_injector: FaultInjector):
#         """
#         Enable fault injection mechanism
        
#         Args:
#             fault_injector: Fault injector instance to use
#         """
#         self.fault_injector = fault_injector
    
#     def disable_fault_injection(self):
#         """Disable fault injection mechanism"""
#         self.fault_injector = None
    
#     def get_fault_statistics(self) -> Optional[Dict[str, Any]]:
#         """
#         Get fault injection statistics
        
#         Returns:
#             Statistics dictionary or None if no fault injector
#         """
#         if self.fault_injector:
#             return self.fault_injector.get_statistics()
#         return None


# # Backwards compatibility - maintain original class name
# class RecordDataPopulator(FaultAwareRecordDataPopulator):
#     """Alias for backwards compatibility"""
    
#     def __init__(self, schema_processor):
#         """
#         Initialize with no fault injection for backwards compatibility
        
#         Args:
#             schema_processor: Schema processor instance
#         """
#         super().__init__(schema_processor, None)
    
#     def populate_record_data(self, seq_id: int, timestamp: int, inject_faults: bool = False, fault_config: dict = None) -> Dict[str, Any]:
#         """
#         Original method without fault injection - FIXED RETURN TYPE
        
#         Args:
#             seq_id: Sequence identifier
#             timestamp: Timestamp in nanoseconds
#             inject_faults: Ignored for backwards compatibility
#             fault_config: Ignored for backwards compatibility
            
#         Returns:
#             Generated data dictionary (single value, not tuple)
#         """
#         # Call the parent method which returns (data, fault_details)
#         data, fault_details = super().populate_record_data(seq_id, timestamp, inject_faults=False)
#         # Return only the data for backwards compatibility
#         return data

   
# # Factory functions for different scenarios
# def create_clean_populator(schema_processor) -> RecordDataPopulator:
#     """
#     Create populator without faults
    
#     Args:
#         schema_processor: Schema processor instance
        
#     Returns:
#         Clean data populator
#     """
#     return RecordDataPopulator(schema_processor)

# def create_development_populator(schema_processor, logger=None) -> FaultAwareRecordDataPopulator:
#     """
#     Create populator with light faults for development
    
#     Args:
#         schema_processor: Schema processor instance
#         logger: Optional logger instance
        
#     Returns:
#         Development populator with light fault injection
#     """
#     from .fault_injector import create_development_fault_injector
#     fault_injector = create_development_fault_injector(schema_processor, logger)
#     return FaultAwareRecordDataPopulator(schema_processor, fault_injector)

# def create_testing_populator(schema_processor, logger=None) -> FaultAwareRecordDataPopulator:
#     """
#     Create populator with diverse faults for testing
    
#     Args:
#         schema_processor: Schema processor instance
#         logger: Optional logger instance
        
#     Returns:
#         Testing populator with diverse fault injection
#     """
#     from .fault_injector import create_testing_fault_injector
#     fault_injector = create_testing_fault_injector(schema_processor, logger)
#     return FaultAwareRecordDataPopulator(schema_processor, fault_injector)

# def create_stress_populator(schema_processor, logger=None) -> FaultAwareRecordDataPopulator:
#     """
#     Create populator with many faults for stress testing
    
#     Args:
#         schema_processor: Schema processor instance
#         logger: Optional logger instance
        
#     Returns:
#         Stress populator with high fault injection rate
#     """
#     from .fault_injector import create_stress_fault_injector
#     fault_injector = create_stress_fault_injector(schema_processor, logger)
#     return FaultAwareRecordDataPopulator(schema_processor, fault_injector)







"""
Specific data generators for different fields -  with Fault Injection support
"""

import random
import string
import struct
import time
from typing import Dict, Any, Union, List, Optional, Tuple

from .types_and_enums import RecordType
from .fault_injector import FaultInjector

class FieldDataGenerator:
    """Data generator for various field types"""
    
    @staticmethod
    def generate_device_id() -> str:
        """
        Generate 8-character ASCII device ID
        
        Returns:
            String containing uppercase letters and digits
        """
        chars = string.ascii_uppercase + string.digits
        return ''.join(random.choices(chars, k=8))
    
    @staticmethod
    def generate_enum_value(field: Dict[str, Any]) -> Union[int, str]:
        """
        Generate enum value from new format
        
        Args:
            field: Field dictionary containing enum mapping
            
        Returns:
            Integer index of selected enum value
        """
        enum_map = field.get("enum", {})
        if enum_map:
            # In new format, keys are numbers as strings and values are strings
            keys = list(enum_map.keys())
            if keys:
                key = random.choice(keys)
                return int(key)  # Return the index as number
        return 0
    
    @staticmethod
    def get_enum_string_value(field: Dict[str, Any], index: int) -> str:
        """
        Get string value of enum by index
        
        Args:
            field: Field dictionary containing enum mapping
            index: Enum index to look up
            
        Returns:
            String value corresponding to index, or "UNKNOWN" if not found
        """
        enum_map = field.get("enum", {})
        return enum_map.get(str(index), "UNKNOWN")
    
    @staticmethod
    def generate_value_bits(value_type: int) -> int:
        """
        Generate value_bits based on value_type (adapted for new schema)
        
        Args:
            value_type: Type indicator (0=FLOAT32, 1=UINT64, 2=INT64, 3=BOOL)
            
        Returns:
            Generated value as integer bits
        """
        # In new schema: 0=FLOAT32, 1=UINT64, 2=INT64, 3=BOOL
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
        Generate metric ID (1-65535) with weighted distribution
        
        Returns:
            Metric ID with higher probability for common metrics (1-100)
        """
        # Higher weight for common metrics (1-100)
        if random.random() < 0.7:
            return random.randint(1, 100)
        else:
            return random.randint(101, 1000)
    
    @staticmethod
    def generate_unit_code() -> int:
        """
        Generate unit code with preference for common units
        
        Returns:
            Unit code (0=none, 1=celsius, 2=watts, 3=percent, 4=MHz, etc.)
        """
        # Common units: 0=none, 1=celsius, 2=watts, 3=percent, 4=MHz, etc.
        common_units = [0, 1, 2, 3, 4, 5, 10, 11, 12]
        if random.random() < 0.8:
            return random.choice(common_units)
        else:
            return random.randint(0, 255)
    
    @staticmethod
    def generate_scale_1eN() -> int:
        """
        Generate scale factor (-9 to 9) with bias toward zero
        
        Returns:
            Scale factor with most values close to 0
        """
        # Most values close to 0
        if random.random() < 0.6:
            return random.randint(-3, 3)
        else:
            return random.randint(-9, 9)
    
    @staticmethod
    def generate_generic_field_value(field: Dict[str, Any]) -> Any:
        """
        Generic field value generation based on field type
        
        Args:
            field: Field dictionary with type and bit information
            
        Returns:
            Generated value appropriate for the field type
        """
        field_type = field.get("original_type", field["type"])
        bits = field["bits"]
        
        if field_type == "enum":
            return FieldDataGenerator.generate_enum_value(field)
        elif "int" in field_type:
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
    """Telemetry record data populator with Fault Injection support"""
    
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
    
    def _generate_clean_data(self, seq_id: int, timestamp: int) -> Dict[str, Any]:
        """
        Generate clean data without faults
        
        Args:
            seq_id: Sequence identifier
            timestamp: Timestamp in nanoseconds
            
        Returns:
            Dictionary containing field data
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
                # GPU index 0-7 typically, up to 255 at most
                data[field_name] = random.randint(0, min(7, (1 << field["bits"]) - 1))
                
            elif field_name == "seq_no":
                data[field_name] = seq_id
                
            elif field_name == "timestamp_ns":
                data[field_name] = timestamp
                
            elif field_name == "scope":
                # enum: 0=DEVICE, 1=BLOCK, 2=THREAD
                scope_value = self.field_generator.generate_enum_value(field)
                data[field_name] = scope_value
                
            elif field_name == "block_id":
                # 0xFFFF if not relevant, otherwise 0-2047
                if data.get("scope", 0) >= 1:  # BLOCK or THREAD
                    data[field_name] = random.randint(0, min(2047, (1 << field["bits"]) - 2))
                else:
                    data[field_name] = 0xFFFF
                    
            elif field_name == "thread_id":
                # 0xFFFF if not relevant, otherwise 0-1023
                if data.get("scope", 0) == 2:  # THREAD
                    data[field_name] = random.randint(0, min(1023, (1 << field["bits"]) - 2))
                else:
                    data[field_name] = 0xFFFF
                    
            elif field_name == "metric_id":
                data[field_name] = self.field_generator.generate_metric_id()
                
            elif field_name == "value_type":
                # enum: 0=FLOAT32, 1=UINT64, 2=INT64, 3=BOOL
                value_type = self.field_generator.generate_enum_value(field)
                data[field_name] = value_type
                
            elif field_name == "value_bits":
                # Depends on value_type
                value_type = data.get("value_type", 0)
                data[field_name] = self.field_generator.generate_value_bits(value_type)
                
            elif field_name == "unit_code":
                data[field_name] = self.field_generator.generate_unit_code()
                
            elif field_name == "scale_1eN":
                data[field_name] = self.field_generator.generate_scale_1eN()
                
            elif field_name == "crc32c":
                # Will be calculated during packing
                data[field_name] = 0
                
            else:
                # Other fields - generic generation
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
        return self.clean_populator.populate_record_data(seq_id, timestamp)
    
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


# Factory functions for different scenarios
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