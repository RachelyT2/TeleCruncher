
"""
Binary record packer with CRC and fixed bit support
"""
import logging
import math
import struct
from typing import Dict, Any

from .binary_schema import BinarySchemaProcessor
# from .crc32c import crc32c
from . import crc32c


class BinaryRecordPacker:
    """Packs records into binary format"""
    
    def __init__(self, processor: BinarySchemaProcessor):
        self.processor = processor
        self.endian_prefix = '<' if processor.endianness == 'little' else '>'
        
   
    def pack_record(self, data: dict) -> bytes:
        """Pack a record into fixed binary format with padding"""
        import math, logging
        # from crc32c import crc32c

        total_bytes = math.ceil(self.processor.total_bits / 8)
        buffer = bytearray(total_bytes)

        for field in self.processor.fields:
            value = data.get(field["name"], 0)
            self._pack_field(buffer, field, value)

        # CRC32C calculation if needed
        if "crc32c" in getattr(self.processor, 'validation', {}):
            crc_config = self.processor.validation["crc32c"]
            crc_field_name = crc_config.get("field")
            if crc_field_name and crc_field_name in self.processor.fields_by_name:
                crc_field = self.processor.fields_by_name[crc_field_name]
                start_bit, end_bit = map(int, crc_config.get("range_bits", "0-319").split("-"))
                start_byte = start_bit // 8
                end_byte = (end_bit + 7) // 8
                temp_buffer = bytearray(buffer)
                crc_start_byte = crc_field["start_bit"] // 8
                crc_end_byte = (crc_field["end_bit"] + 7) // 8
                for i in range(crc_start_byte, min(crc_end_byte, len(temp_buffer))):
                    temp_buffer[i] = 0
                crc_data = bytes(temp_buffer[start_byte:min(end_byte, len(temp_buffer))])
                crc_value = crc32c(crc_data)
                self._pack_field(buffer, crc_field, crc_value)
                logging.debug(f"CRC32C calculated: 0x{crc_value:08X}")

        # Convert to bytes and pad to max size
        packed_data = bytes(buffer)
        MAX_RECORD_SIZE = 91
        if len(packed_data) < MAX_RECORD_SIZE:
            packed_data += b'\x00' * (MAX_RECORD_SIZE - len(packed_data))
        return packed_data


    def _pack_field(self, buffer: bytearray, field: dict, value):
        """Pack a single field into the buffer, handling bytes and numeric types safely"""
        import struct, logging

        start_bit = field["start_bit"]
        bits = field["bits"]
        field_type = str(field["type"]).lower()  # חשוב להמיר ל-lowercase

        # --- Handle bytes fields (ASCII / np.bytes_) ---
        if field_type in ("bytes", "np.bytes_"):
            if isinstance(value, str):
                value_bytes = value.encode('ascii')[:bits // 8]
            elif isinstance(value, (bytes, bytearray)):
                value_bytes = bytes(value)[:bits // 8]
            else:
                value_bytes = str(value).encode('ascii')[:bits // 8]

            # Pad to exact length
            value_bytes = value_bytes.ljust(bits // 8, b'\x00')

            # Write byte-aligned
            start_byte = start_bit // 8
            for i, bval in enumerate(value_bytes):
                if start_byte + i < len(buffer):
                    buffer[start_byte + i] = bval

            return 
        # --- Handle numeric types ---
        if isinstance(value, float):
            if field_type == "np.float32":
                value = struct.unpack('I', struct.pack('f', value))[0]
            elif field_type == "np.float64":
                value = struct.unpack('Q', struct.pack('d', value))[0]

        try:
            int_value = int(value) & ((1 << bits) - 1)
        except (ValueError, TypeError):
            logging.warning(f"Skipping numeric conversion for non-numeric value: {value}")
            int_value = 0

        # --- Write byte-aligned numeric ---
        if start_bit % 8 == 0 and bits % 8 == 0:
            start_byte = start_bit // 8
            for i in range(bits // 8):
                buffer[start_byte + i] = (int_value >> (8 * i)) & 0xFF
        else:
            # --- Bit-aligned numeric ---
            self._write_bits(buffer, start_bit, bits, int_value)

    
    def _write_bits(self, buffer: bytearray, start_bit: int, num_bits: int, value: int):
        """Write bits to buffer"""
        try:
            if self.processor.endianness == 'little':
                # Little-endian bit order
                for bit_offset in range(num_bits):
                    bit_pos = start_bit + bit_offset
                    byte_pos = bit_pos // 8
                    bit_in_byte = bit_pos % 8
                    
                    if byte_pos < len(buffer):
                        bit_value = (value >> bit_offset) & 1
                        if bit_value:
                            buffer[byte_pos] |= (1 << bit_in_byte)
                        else:
                            buffer[byte_pos] &= ~(1 << bit_in_byte)
            else:
                # Big-endian bit order
                for bit_offset in range(num_bits):
                    bit_pos = start_bit + bit_offset
                    byte_pos = bit_pos // 8
                    bit_in_byte = 7 - (bit_pos % 8)  # MSB first
                    
                    if byte_pos < len(buffer):
                        bit_value = (value >> (num_bits - 1 - bit_offset)) & 1
                        if bit_value:
                            buffer[byte_pos] |= (1 << bit_in_byte)
                        else:
                            buffer[byte_pos] &= ~(1 << bit_in_byte)
        except Exception as e:
            logging.error(f"Error writing bits at position {start_bit}: {e}")
            raise

    def verify_crc32c(self, data: bytes) -> bool:
        """Verify CRC32C checksum of packed binary data"""
        try:
            if "crc32c" not in self.processor.validation:
                return True  # No CRC validation configured
                
            crc_config = self.processor.validation["crc32c"]
            crc_field_name = crc_config.get("field")
            
            if not crc_field_name or crc_field_name not in self.processor.fields_by_name:
                return True  # No CRC field configured
                
            crc_field = self.processor.fields_by_name[crc_field_name]
            
            # Extract the stored CRC
            crc_start_bit = crc_field["start_bit"]
            crc_bits = crc_field["bits"]
            stored_crc = self._extract_field_value(data, crc_start_bit, crc_bits)
            
            # Calculate expected CRC
            range_bits = crc_config.get("range_bits", "0-319")
            start_bit, end_bit = map(int, range_bits.split("-"))
            start_byte = start_bit // 8
            end_byte = (end_bit + 7) // 8
            
            # Create data for CRC calculation (zero the CRC field)
            temp_data = bytearray(data)
            crc_start_byte = crc_start_bit // 8
            crc_end_byte = (crc_field["end_bit"] + 7) // 8
            
            for i in range(crc_start_byte, min(crc_end_byte, len(temp_data))):
                temp_data[i] = 0
                
            # Calculate CRC on the defined range
            crc_data = bytes(temp_data[start_byte:min(end_byte, len(temp_data))])  # Convert to bytes
            calculated_crc = crc32c(crc_data)
            
            return stored_crc == calculated_crc
            
        except Exception as e:
            logging.error(f"Error verifying CRC32C: {e}")
            return False
    
    def _extract_field_value(self, data: bytes, start_bit: int, num_bits: int) -> int:
        """Extract field value from binary data"""
        value = 0
        
        if self.processor.endianness == 'little':
            for bit_offset in range(num_bits):
                bit_pos = start_bit + bit_offset
                byte_pos = bit_pos // 8
                bit_in_byte = bit_pos % 8
                
                if byte_pos < len(data):
                    bit_value = (data[byte_pos] >> bit_in_byte) & 1
                    value |= (bit_value << bit_offset)
        else:
            for bit_offset in range(num_bits):
                bit_pos = start_bit + bit_offset
                byte_pos = bit_pos // 8
                bit_in_byte = 7 - (bit_pos % 8)
                
                if byte_pos < len(data):
                    bit_value = (data[byte_pos] >> bit_in_byte) & 1
                    value |= (bit_value << (num_bits - 1 - bit_offset))
                    
        return value