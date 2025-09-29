#!/usr/bin/env python3
"""
Binary GPU Telemetry File Decoder
Decodes binary files according to the GPU telemetry schema
"""

import struct
import json
import argparse
from pathlib import Path
from typing import Dict, Any, List

class BinaryDecoder:
    def __init__(self, schema_file: str = None):
        """Initialize decoder with schema"""
        if schema_file:
            with open(schema_file, 'r') as f:
                self.schema = json.load(f)
        else:
            # Default GPU telemetry schema
            self.schema = {
                "schema_name": "gpu_telemetry_flat_v1",
                "endianness": "little",
                "total_bits": 352,
                "fields": [
                    {"name": "schema_id", "type": "uint8", "bits": 8, "pos": "0-7"},
                    {"name": "device_id_ascii", "type": "bytes", "bits": 64, "pos": "8-71"},
                    {"name": "gpu_index", "type": "uint8", "bits": 8, "pos": "72-79"},
                    {"name": "seq_no", "type": "uint32", "bits": 32, "pos": "80-111"},
                    {"name": "timestamp_ns", "type": "uint64", "bits": 64, "pos": "112-175"},
                    {"name": "scope", "type": "enum", "bits": 8, "pos": "176-183", 
                     "values": ["DEVICE", "BLOCK", "THREAD"]},
                    {"name": "block_id", "type": "uint16", "bits": 16, "pos": "184-199"},
                    {"name": "thread_id", "type": "uint16", "bits": 16, "pos": "200-215"},
                    {"name": "metric_id", "type": "enum", "bits": 16, "pos": "216-231",
                     "values": ["TEMPERATURE", "FREQUENCY", "POWER", "UTILIZATION", "MEMORY_USAGE"]},
                    {"name": "value_type", "type": "enum", "bits": 8, "pos": "232-239",
                     "values": ["FLOAT32", "UINT64", "INT64", "BOOL"]},
                    {"name": "value_bits", "type": "uint64", "bits": 64, "pos": "240-303"},
                    {"name": "unit_code", "type": "enum", "bits": 8, "pos": "304-311",
                     "values": ["C", "W", "%", "MHz", "GB"]},
                    {"name": "scale_1eN", "type": "int8", "bits": 8, "pos": "312-319"},
                    {"name": "crc32c", "type": "uint32", "bits": 32, "pos": "320-351"}
                ]
            }
        
        self.record_size = self.schema["total_bits"] // 8
        self.endian = '<' if self.schema["endianness"] == "little" else '>'
        
    def decode_file(self, binary_file: str) -> List[Dict[str, Any]]:
        """Decode entire binary file"""
        records = []
        
        with open(binary_file, 'rb') as f:
            data = f.read()
            
        print(f"File size: {len(data)} bytes")
        print(f"Record size: {self.record_size} bytes")
        print(f"Expected records: {len(data) // self.record_size}")
        
        # Decode records
        for i in range(0, len(data), self.record_size):
            if i + self.record_size <= len(data):
                record_data = data[i:i + self.record_size]
                record = self.decode_record(record_data, i // self.record_size)
                records.append(record)
            else:
                print(f"Warning: Incomplete record at offset {i}")
                
        return records
    
    def decode_record(self, data: bytes, record_num: int = 0) -> Dict[str, Any]:
        """Decode a single record"""
        record = {"_record_number": record_num}
        
        print(f"\n--- Record {record_num} ---")
        print(f"Raw hex: {data[:16].hex()} ... (showing first 16 bytes)")
        
        for field in self.schema["fields"]:
            field_name = field["name"]
            start_bit, end_bit = map(int, field["pos"].split("-"))
            bits = field["bits"]
            field_type = field["type"]
            
            # Extract raw value
            raw_value = self._extract_bits(data, start_bit, bits)
            
            # Convert based on type
            if field_type == "bytes":
                # ASCII string
                start_byte = start_bit // 8
                num_bytes = bits // 8
                value = data[start_byte:start_byte + num_bytes].rstrip(b'\x00').decode('ascii', errors='replace')
            elif field_type == "enum":
                # Enum value
                enum_values = field.get("values", [])
                if raw_value < len(enum_values):
                    value = enum_values[raw_value]
                else:
                    value = f"UNKNOWN_{raw_value}"
            elif field_type == "int8":
                # Signed 8-bit
                value = raw_value if raw_value < 128 else raw_value - 256
            elif "uint" in field_type:
                # Unsigned integer
                value = raw_value
            elif "int" in field_type:
                # Signed integer
                max_val = 1 << (bits - 1)
                value = raw_value if raw_value < max_val else raw_value - (1 << bits)
            else:
                value = raw_value
            
            record[field_name] = value
            print(f"  {field_name}: {value} (raw: 0x{raw_value:0{(bits+3)//4}x})")
            
        return record
    
    def _extract_bits(self, data: bytes, start_bit: int, num_bits: int) -> int:
        """Extract bits from binary data"""
        value = 0
        
        if self.schema["endianness"] == "little":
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
    
    def hex_dump(self, binary_file: str, max_records: int = 5):
        """Show hex dump of binary file"""
        with open(binary_file, 'rb') as f:
            data = f.read()
            
        print(f"\n=== HEX DUMP ({binary_file}) ===")
        print(f"File size: {len(data)} bytes")
        
        records_to_show = min(max_records, len(data) // self.record_size)
        
        for record_idx in range(records_to_show):
            start_offset = record_idx * self.record_size
            end_offset = start_offset + self.record_size
            record_data = data[start_offset:end_offset]
            
            print(f"\nRecord {record_idx} (offset {start_offset:04x}):")
            
            for i in range(0, len(record_data), 16):
                chunk = record_data[i:i+16]
                hex_str = ' '.join(f'{b:02x}' for b in chunk)
                ascii_str = ''.join(chr(b) if 32 <= b <= 126 else '.' for b in chunk)
                print(f"  {start_offset+i:04x}: {hex_str:<48} |{ascii_str}|")


def main():
    parser = argparse.ArgumentParser(description='Decode GPU telemetry binary files')
    parser.add_argument('binary_file', help='Binary file to decode')
    parser.add_argument('--schema', help='JSON schema file (optional)')
    parser.add_argument('--output', '-o', help='Output JSON file')
    parser.add_argument('--hex-dump', action='store_true', help='Show hex dump')
    parser.add_argument('--max-records', type=int, default=10, help='Max records to process')
    
    args = parser.parse_args()
    
    if not Path(args.binary_file).exists():
        print(f"Error: File {args.binary_file} not found")
        return
    
    # Initialize decoder
    decoder = BinaryDecoder(args.schema)
    
    # Show hex dump if requested
    if args.hex_dump:
        decoder.hex_dump(args.binary_file, args.max_records)
        print("\n" + "="*80 + "\n")
    
    # Decode records
    records = decoder.decode_file(args.binary_file)
    
    # Limit output
    if len(records) > args.max_records:
        print(f"\nShowing first {args.max_records} of {len(records)} records:")
        records = records[:args.max_records]
    
    # Output results
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(records, f, indent=2)
        print(f"\nDecoded data saved to {args.output}")
    else:
        print(f"\n=== DECODED RECORDS ===")
        for record in records:
            print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
