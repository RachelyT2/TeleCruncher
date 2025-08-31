import json
import struct
import logging
from typing import Dict, Any, Optional
from datetime import datetime
import time
from schemas.scope_enum import ScopeEnum
from schemas.value_type_enum import ValueTypeEnum

try:
    import dpnp as np
    backend = "cuda"
except ImportError:
    import numpy as np
    backend = "cpu"


class TelemetryCodec:
    def __init__(self, file_path: str):
        # Set up logging
        self.logger = logging.getLogger(__name__)
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

        # Set up schema
        self.schema = self._load_schema(file_path)
        if not self.schema:
            self.logger.critical("Failed to load schema, codec will not function properly")
            return

        self.field_order = list(self.schema.keys())
        self._validate_schema()
        # TODO: fix to schema that include setups like "np.uint8" instead of "uint8" and enums and headers that are not include 'type' or 'bits'
        self.packers = {
            "string": self._pack_string,
            "int": self._pack_int,
            "float": self._pack_float,
            "bool": lambda d, v, n: struct.pack("B", 1 if v else 0),
            "enum": self._pack_enum,
            "time": self._pack_time,
        }

    def _log_warning(self, message: str, field_name: str = None) -> None:
        if field_name:
            full_msg = f"Field '{field_name}': {message}"
        else:
            full_msg = message
        self.logger.warning(full_msg)

    def _load_schema(self, file_path: str) -> Dict[str, Any]:
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            self.logger.error(f"Schema file not found: {file_path}")
            return {}
        except json.JSONDecodeError as e:
            self.logger.error(f"Invalid JSON in schema file {file_path}: {e}")
            return {}
        except Exception as e:
            self.logger.error(f"Unexpected error loading schema file {file_path}: {e}")
            return {}

    def _validate_schema(self) -> bool:
        if not self.schema or self.schema == {}:
            self.logger.error("Schema is empty, validation failed")
            return False

        # TODO: fix to schema that include setups like "np.uint8" instead of "uint8" and enums and headers that are not include 'type' or 'bits'
        valid = True
        for field_name, field_def in self.schema.items():
            if 'type' not in field_def:
                self.logger.error(f"Field '{field_name}' missing 'type' definition")
                valid = False
                continue

            field_type = field_def['type']
            match field_type:
                case 'string' | 'int' | 'float' | 'bool' | 'enum' | 'time':
                    pass
                case _:
                    self.logger.error(f"Unsupported type '{field_type}' for field '{field_name}'")
                    valid = False

        return valid

    def _get_struct_format(self, bits: int, signed: bool = False) -> Optional[str]:
        fmts = {
            8:  'b' if signed else 'B',
            16: '<h' if signed else '<H',
            32: '<i' if signed else '<I',
            64: '<q' if signed else '<Q'
        }
        return fmts.get(bits)

    def _pack_field(self, field_name: str, value: Any) -> bytes:
        field_def = self.schema.get(field_name)
        if not field_def:
            raise ValueError(f"Field '{field_name}' not found in schema")

        field_type = field_def.get("type")
        if not field_type:
            return b''
        packer = self.packers.get(field_type)
        if not packer:
            raise ValueError(f"Unhandled field type '{field_type}' for field '{field_name}'")

        return packer(field_def, value, field_name)

    def _pack_string(self, field_def: Dict[str, Any], value: Any, field_name: str) -> bytes:
        length = field_def.get('length', len(str(value)))
        encoded = str(value).encode('utf-8')
        if len(encoded) > length:
            self._log_warning(f"string value truncated from {len(encoded)} to {length} bytes", field_name)
            encoded = encoded[:length]
        else:
            encoded = encoded.ljust(length, b'\x00')
        return encoded

    def _clamp(self, value: int, bits: int, field_name: str = None) -> int:
        max_val = (1 << bits) - 1
        if value < 0 or value > max_val:
            self._log_warning(f"value {value} clamped to {bits}-bit range", field_name)
        return value & max_val

    def _pack_int(self, field_def, value, field_name):
        bits = field_def.get("bits", 32)
        fmt = self._get_struct_format(bits)
        if not fmt:
            raise ValueError(f"unsupported int bits: {bits} for field '{field_name}'")
        return struct.pack(fmt, self._clamp(int(value), bits, field_name))

    def _pack_float(self, field_def: Dict[str, Any], value: Any, field_name: str) -> bytes:
        min_val = field_def.get('min', float('-inf'))
        max_val = field_def.get('max', float('inf'))
        precision_bits = field_def.get('precision_bits', 32)

        float_value = float(value)
        if float_value < min_val or float_value > max_val:
            self._log_warning(f"float value {float_value} clamped to range [{min_val}, {max_val}]", field_name)
        clamped_value = max(min_val, min(max_val, float_value))

        match precision_bits:
            case p if p <= 16:
                return self._pack_float_scaled(clamped_value, min_val, max_val, 16, field_name)
            case p if p <= 24:
                return self._pack_float_scaled(clamped_value, min_val, max_val, 24, field_name)
            case _:
                return struct.pack('<f', clamped_value)

    def _pack_float_scaled(self, value: float, min_val: float, max_val: float, bits: int, field_name: str) -> bytes:
        if min_val != float('-inf') and max_val != float('inf'):
            scale = (2**bits - 1) / (max_val - min_val)
            scaled = int((value - min_val) * scale)
            clamped_scaled = self._clamp(scaled, bits, field_name)
            if bits == 16:
                return struct.pack('<H', clamped_scaled)
            elif bits == 24:
                return struct.pack('<I', clamped_scaled)[:3]
        return struct.pack('<f', value)[:bits//8]

    def _pack_enum(self, field_def: Dict[str, Any], value: Any, field_name: str) -> bytes:
        values = field_def.get('values', [])
        str_value = str(value)
        if str_value not in values:
            raise ValueError(f"invalid enum value '{value}' for field '{field_name}', valid: {values}")

        index = values.index(str_value)
        bits_needed = max(8, (len(values) - 1).bit_length())
        format_str = self._get_struct_format(bits_needed, signed=False)
        if format_str is None:
            raise ValueError(f"too many enum values ({len(values)}) for field '{field_name}'")

        return struct.pack(format_str, self._clamp(index, bits_needed, field_name))

    def _pack_time(self, field_def: Dict[str, Any], value: Any, field_name: str) -> bytes:
        bits = field_def.get('bits', 64)
        format_str = self._get_struct_format(bits, signed=False)
        if format_str is None:
            raise ValueError(f"unsupported time bits: {bits} for field '{field_name}'")

        match value:
            case datetime():
                timestamp = int(value.timestamp())
            case int() | float():
                timestamp = int(value)
            case _:
                self._log_warning("invalid time value type, using current time", field_name)
                timestamp = int(time.time())

        clamped_timestamp = self._clamp(timestamp, bits, field_name)
        return struct.pack(format_str, clamped_timestamp)

    def encode(self, data: Dict[str, Any]) -> Optional[bytes]:
        if not isinstance(data, dict):
            self.logger.error("Data must be a dictionary")
            return None

        if not self.schema:
            self.logger.error("No valid schema loaded, cannot encode")
            return None

        try:
            result = b''
            for field_name in self.field_order:
                if field_name not in data:
                    raise ValueError(f"missing required field: '{field_name}'")

                field_bytes = self._pack_field(field_name, data[field_name])
                result += field_bytes

            self.logger.debug(f"Successfully encoded {len(result)} bytes")
            return result

        except (ValueError, struct.error, OverflowError) as e:
            self.logger.error(f"Encoding failed: {e}")
            return None
        except Exception as e:
            self.logger.error(f"Unexpected error during encoding: {e}")
            return None


#     def _unpack_field(self, field_name: str, data: bytes, offset: int) -> Tuple[Any, int]:
#         """Unpack a single field from bytes and return (value, new_offset)."""
#         if field_name not in self.schema:
#             self.logger.error(f"Field '{field_name}' not found in schema")
#             return None, offset
            
#         field_def = self.schema[field_name]
#         field_type = field_def['type']
        
#         try:
#             match field_type:
#                 case 'string':
#                     return self._unpack_string(field_def, data, offset, field_name)
#                 case 'int':
#                     return self._unpack_int(field_def, data, offset, field_name)
#                 case 'float':
#                     return self._unpack_float(field_def, data, offset, field_name)
#                 case 'bool':
#                     return self._unpack_bool(data, offset, field_name)
#                 case 'enum':
#                     return self._unpack_enum(field_def, data, offset, field_name)
#                 case 'time':
#                     return self._unpack_time(field_def, data, offset, field_name)
#                 case _:
#                     self.logger.error(f"Unhandled field type '{field_type}' for field '{field_name}'")
#                     return None, offset
                    
#         except (struct.error, ValueError, OverflowError) as e:
#             self.logger.error(f"Error unpacking field '{field_name}' at offset {offset}: {e}")
#             return None, offset
#         except Exception as e:
#             self.logger.error(f"Unexpected error unpacking field '{field_name}': {e}")
#             return None, offset
    
#     def _unpack_string(self, field_def: Dict[str, Any], data: bytes, offset: int, field_name: str) -> Tuple[str, int]:
#         """Unpack string field."""
#         length = field_def.get('length', 0)
#         if offset + length > len(data):
#             self.logger.error(f"Not enough data for string field '{field_name}': need {length} bytes, have {len(data) - offset}")
#             return None, offset
        
#         raw_bytes = data[offset:offset + length]
#         # Remove null padding
#         value = raw_bytes.rstrip(b'\x00').decode('utf-8', errors='replace')
#         return value, offset + length
    
#     def _unpack_int(self, field_def: Dict[str, Any], data: bytes, offset: int, field_name: str) -> Tuple[int, int]:
#         """Unpack integer field."""
#         bits = field_def.get('bits', 32)
#         format_str = self._get_struct_format_for_int(bits)
        
#         if format_str is None:
#             self.logger.error(f"Unsupported int bits: {bits} for field '{field_name}'")
#             return None, offset
        
#         size = struct.calcsize(format_str)
#         if offset + size > len(data):
#             self.logger.error(f"Not enough data for int field '{field_name}': need {size} bytes, have {len(data) - offset}")
#             return None, offset
        
#         value = struct.unpack(format_str, data[offset:offset + size])[0]
#         return value, offset + size
    
#     def _unpack_float(self, field_def: Dict[str, Any], data: bytes, offset: int, field_name: str) -> Tuple[float, int]:
#         """Unpack float field."""
#         min_val = field_def.get('min', float('-inf'))
#         max_val = field_def.get('max', float('inf'))
#         precision_bits = field_def.get('precision_bits', 32)
        
#         match precision_bits:
#             case p if p <= 16:
#                 return self._unpack_float_16(min_val, max_val, data, offset, field_name)
#             case p if p <= 24:
#                 return self._unpack_float_24(min_val, max_val, data, offset, field_name)
#             case _:
#                 size = struct.calcsize('<f')
#                 if offset + size > len(data):
#                     self.logger.error(f"Not enough data for float field '{field_name}': need {size} bytes, have {len(data) - offset}")
#                     return None, offset
#                 value = struct.unpack('<f', data[offset:offset + size])[0]
#                 return value, offset + size
    
#     def _unpack_float_16(self, min_val: float, max_val: float, data: bytes, offset: int, field_name: str) -> Tuple[float, int]:
#         """Unpack 16-bit float."""
#         if offset + 2 > len(data):
#             self.logger.error(f"Not enough data for float field '{field_name}': need 2 bytes, have {len(data) - offset}")
#             return None, offset
        
#         if min_val != float('-inf') and max_val != float('inf'):
#             # Unpack scaled integer
#             scaled = struct.unpack('<H', data[offset:offset + 2])[0]
#             scale = (max_val - min_val) / (2**16 - 1)
#             value = min_val + (scaled * scale)
#             return value, offset + 2
#         else:
#             # Approximate half precision
#             raw_value = struct.unpack('<f', data[offset:offset + 2] + b'\x00\x00')[0]
#             return raw_value, offset + 2
    
#     def _unpack_float_24(self, min_val: float, max_val: float, data: bytes, offset: int, field_name: str) -> Tuple[float, int]:
#         """Unpack 24-bit float."""
#         if min_val != float('-inf') and max_val != float('inf'):
#             if offset + 3 > len(data):
#                 self.logger.error(f"Not enough data for float field '{field_name}': need 3 bytes, have {len(data) - offset}")
#                 return None, offset
#             # Unpack 24-bit scaled integer
#             scaled = struct.unpack('<I', data[offset:offset + 3] + b'\x00')[0]
#             scale = (max_val - min_val) / (2**24 - 1)
#             value = min_val + (scaled * scale)
#             return value, offset + 3
#         else:
#             if offset + 4 > len(data):
#                 self.logger.error(f"Not enough data for float field '{field_name}': need 4 bytes, have {len(data) - offset}")
#                 return None, offset
#             raw_value = struct.unpack('<f', data[offset:offset + 4])[0]
#             return raw_value, offset + 4
    
#     def _unpack_bool(self, data: bytes, offset: int, field_name: str) -> Tuple[bool, int]:
#         """Unpack boolean field."""
#         if offset + 1 > len(data):
#             self.logger.error(f"Not enough data for bool field '{field_name}': need 1 byte, have {len(data) - offset}")
#             return None, offset
        
#         value = bool(struct.unpack('B', data[offset:offset + 1])[0])
#         return value, offset + 1
    
#     def _unpack_enum(self, field_def: Dict[str, Any], data: bytes, offset: int, field_name: str) -> Tuple[str, int]:
#         """Unpack enum field."""
#         values = field_def.get('values', [])
#         format_str = self._get_struct_format(len(values))
        
#         if format_str is None:
#             self.logger.error(f"Too many enum values ({len(values)}) for field '{field_name}'")
#             return None, offset
        
#         size = struct.calcsize(format_str)
#         if offset + size > len(data):
#             self.logger.error(f"Not enough data for enum field '{field_name}': need {size} bytes, have {len(data) - offset}")
#             return None, offset
        
#         index = struct.unpack(format_str, data[offset:offset + size])[0]
        
#         if index >= len(values):
#             self.logger.error(f"Invalid enum index {index} for field '{field_name}', max index: {len(values)-1}")
#             return None, offset
        
#         return values[index], offset + size
    
#     def _unpack_time(self, field_def: Dict[str, Any], data: bytes, offset: int, field_name: str) -> Tuple[datetime, int]:
#         """Unpack time field."""
#         bits = field_def.get('bits', 64)
#         format_str = self._get_struct_format(bits)
        
#         if format_str is None:
#             self.logger.error(f"Unsupported time bits: {bits} for field '{field_name}'")
#             return None, offset
        
#         size = struct.calcsize(format_str)
#         if offset + size > len(data):
#             self.logger.error(f"Not enough data for time field '{field_name}': need {size} bytes, have {len(data) - offset}")
#             return None, offset
        
#         timestamp = struct.unpack(format_str, data[offset:offset + size])[0]
#         return datetime.fromtimestamp(timestamp), offset + size

    
#     def decode(self, data: bytes) -> Optional[Dict[str, Any]]:
#         """Decode bytes to a dictionary according to the schema."""
#         if not isinstance(data, (bytes, bytearray)):
#             self.logger.error("Data must be bytes or bytearray")
#             return None
        
#         if not self.schema:
#             self.logger.error("No valid schema loaded, cannot decode")
#             return None
        
#         result = {}
#         offset = 0
        
#         for field_name in self.field_order:
#             if offset >= len(data):
#                 self.logger.error(f"Not enough data to decode field '{field_name}', only {len(data)} bytes available")
#                 return None
            
#             value, offset = self._unpack_field(field_name, data, offset)
#             if value is None:
#                 self.logger.error(f"Failed to unpack field '{field_name}', aborting decode")
#                 return None
#             result[field_name] = value
        
#         self.logger.debug(f"Successfully decoded {len(result)} fields")
#         return result
    
#     def get_message_size(self) -> int:
#         """Calculate the expected size of a message in bytes."""
#         if not self.schema:
#             self.logger.error("No valid schema loaded, cannot calculate message size")
#             return 0
            
#         total_size = 0
#         for field_name, field_def in self.schema.items():
#             field_type = field_def['type']
            
#             match field_type:
#                 case 'string':
#                     total_size += field_def.get('length', 0)
#                 case 'int':
#                     bits = field_def.get('bits', 32)
#                     format_str = self._get_struct_format(bits)
#                     if format_str:
#                         total_size += struct.calcsize(format_str)
#                 case 'float':
#                     precision_bits = field_def.get('precision_bits', 32)
#                     min_val = field_def.get('min', float('-inf'))
#                     max_val = field_def.get('max', float('inf'))
                    
#                     match precision_bits:
#                         case p if p <= 16:
#                             total_size += 2
#                         case p if p <= 24:
#                             if min_val != float('-inf') and max_val != float('inf'):
#                                 total_size += 3  # 24-bit scaled integer
#                             else:
#                                 total_size += 4  # Regular 32-bit float
#                         case _:
#                             total_size += 4  # 32-bit float
#                 case 'bool':
#                     total_size += 1
#                 case 'enum':
#                     values = field_def.get('values', [])
#                     format_str = self._get_struct_format(len(values))
#                     if format_str:
#                         total_size += struct.calcsize(format_str)
#                 case 'time':
#                     bits = field_def.get('bits', 64)
#                     format_str = self._get_struct_format(bits)
#                     if format_str:
#                         total_size += struct.calcsize(format_str)
                
#         return total_size


# # Example usage and test
# if __name__ == "__main__":
#     # Set up logging
#     logging.basicConfig(level=logging.INFO)
    
#     # Create a test schema file
#     test_schema = {
#         "device_id": {
#             "type": "string",
#             "length": 8,
#             "description": "Unique device identifier"
#         },
#         "timestamp": {
#             "type": "time",
#             "bits": 64,
#             "description": "Event timestamp"
#         },
#         "temperature": {
#             "type": "float",
#             "min": -40.0,
#             "max": 85.0,
#             "precision_bits": 16,
#             "description": "Temperature reading in Celsius"
#         },
#         "humidity": {
#             "type": "float",
#             "min": 0.0,
#             "max": 100.0,
#             "precision_bits": 8,
#             "description": "Humidity percentage"
#         },
#         "status": {
#             "type": "enum",
#             "values": ["active", "idle", "error", "maintenance"],
#             "description": "Device status"
#         },
#         "error_code": {
#             "type": "int",
#             "bits": 16,
#             "description": "Error code if applicable"
#         },
#         "battery_level": {
#             "type": "int",
#             "bits": 8,
#             "description": "Battery level 0-100"
#         },
#         "is_charging": {
#             "type": "bool",
#             "description": "Whether device is charging"
#         }
#     }
    
#     # Save test schema
#     with open('test_schema.json', 'w') as f:
#         json.dump(test_schema, f, indent=2)
    
#     # Test the codec
#     codec = TelemetryCodec('test_schema.json')
    
#     # Test data
#     test_data = {
#         "device_id": "DEV001",
#         "timestamp": datetime.now(),
#         "temperature": 23.5,
#         "humidity": 65.0,
#         "status": "active",
#         "error_code": 0,
#         "battery_level": 85,
#         "is_charging": False
#     }
    
#     # Encode
#     encoded = codec.encode(test_data)
#     if encoded:
#         print(f"Encoded size: {len(encoded)} bytes")
#         print(f"Expected size: {codec.get_message_size()} bytes")
        
#         # Decode
#         decoded = codec.decode(encoded)
#         if decoded:
#             print("Original:", test_data)
#             print("Decoded:", decoded)
#         else:
#             print("Decode failed")
#     else:
#         print("Encode failed")
    
#     # Cleanup
#     import os
#     try:
#         os.remove('test_schema.json')
#     except:
#         pass