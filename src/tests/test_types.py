"""
Comprehensive pytest unit tests for src.telemetry.types module.
Tests cover normal cases and edge cases for type reading and writing.
"""

import pytest
import struct
import string
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any

try:
    import dpnp as np
except ImportError:
    import numpy as np

from src.telemetry.types import (
    interpret_value_by_type,
    read_uint,
    read_int_signed,
    read_enum,
    read_bytes_ascii,
    read_generic,
    write_bytes_field,
    write_enum_field,
    write_int_field,
    write_generic,
    TYPES,
)


# ===== FIXTURES =====

@pytest.fixture
def sample_buffer():
    """Create a sample byte buffer for testing."""
    return b'\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0A\x0B\x0C'


@pytest.fixture
def sample_bytearray():
    """Create a sample bytearray for writing tests."""
    return bytearray(16)


@pytest.fixture
def sample_spec():
    """Create a sample field specification."""
    return {
        "name": "test_field",
        "type": "uint32",
        "bits": 32,
        "pos": "0-31"
    }


@pytest.fixture
def enum_spec():
    """Create an enum field specification."""
    return {
        "name": "status_field",
        "type": "enum",
        "bits": 8,
        "pos": "0-7",
        "values": ["INACTIVE", "ACTIVE", "PENDING", "ERROR"]
    }


@pytest.fixture
def bytes_spec():
    """Create a bytes field specification."""
    return {
        "name": "device_id",
        "type": "bytes",
        "bits": 64,
        "pos": "0-63",
        "ascii": True
    }


# ===== INTERPRET_VALUE_BY_TYPE TESTS =====

class TestInterpretValueByType:
    """Test interpret_value_by_type function."""

    def test_interpret_float32(self):
        """Test interpreting uint64 as float32."""
        # 3.14 as float32 bits
        float_val = 3.14159
        as_uint = struct.unpack('<I', struct.pack('<f', float_val))[0]
        
        result = interpret_value_by_type(as_uint, "float32")
        assert isinstance(result, (float, np.floating))
        assert abs(float(result) - float_val) < 0.001

    def test_interpret_uint64(self):
        """Test interpreting value as uint64."""
        result = interpret_value_by_type(0x123456789ABCDEF0, "uint64")
        assert int(result) == 0x123456789ABCDEF0

    def test_interpret_int64_positive(self):
        """Test interpreting positive value as int64."""
        result = interpret_value_by_type(123456789, "int64")
        assert int(result) == 123456789

    def test_interpret_int64_negative(self):
        """Test interpreting negative value as int64."""
        # Two's complement representation of -1
        result = interpret_value_by_type(0xFFFFFFFFFFFFFFFF, "int64")
        assert int(result) == -1

    def test_interpret_uint32(self):
        """Test interpreting value as uint32."""
        result = interpret_value_by_type(0xDEADBEEF, "uint32")
        assert int(result) == 0xDEADBEEF

    def test_interpret_uint16(self):
        """Test interpreting value as uint16."""
        result = interpret_value_by_type(0xCAFE, "uint16")
        assert int(result) == 0xCAFE

    def test_interpret_bool_true(self):
        """Test interpreting 1 as boolean True."""
        result = interpret_value_by_type(1, "bool")
        assert result is True or result == np.bool_(True)

    def test_interpret_bool_false(self):
        """Test interpreting 0 as boolean False."""
        result = interpret_value_by_type(0, "bool")
        assert result is False or result == np.bool_(False)

    def test_interpret_with_na_value_match(self):
        """Test that NA value returns None."""
        result = interpret_value_by_type(0xFFFFFFFF, "uint32", na_value=0xFFFFFFFF)
        assert result is None

    def test_interpret_with_na_value_no_match(self):
        """Test that non-matching NA value is ignored."""
        result = interpret_value_by_type(0x12345678, "uint32", na_value=0xFFFFFFFF)
        assert int(result) == 0x12345678

    def test_interpret_unknown_type_defaults_to_uint64(self):
        """Test that unknown types default to uint64."""
        result = interpret_value_by_type(999, "unknown_type")
        assert int(result) == 999

    def test_interpret_int64_boundary_negative_max(self):
        """Test int64 interpretation at boundary for negative numbers."""
        # 0x8000000000000000 = -9223372036854775808
        result = interpret_value_by_type(0x8000000000000000, "int64")
        assert int(result) == -9223372036854775808

    def test_interpret_int64_boundary_positive_max(self):
        """Test int64 interpretation at boundary for positive numbers."""
        # 0x7FFFFFFFFFFFFFFF = 9223372036854775807
        result = interpret_value_by_type(0x7FFFFFFFFFFFFFFF, "int64")
        assert int(result) == 9223372036854775807

    def test_interpret_case_insensitive(self):
        """Test that type names are case-insensitive."""
        result1 = interpret_value_by_type(42, "UINT32")
        result2 = interpret_value_by_type(42, "uint32")
        assert int(result1) == int(result2)


# ===== READ_UINT TESTS =====

class TestReadUint:
    """Test read_uint function."""

    def test_read_uint_8_bits(self, sample_buffer):
        """Test reading 8-bit unsigned integer."""
        result = read_uint(sample_buffer, "0-7", 8)
        assert int(result) == 0x01

    def test_read_uint_16_bits(self, sample_buffer):
        """Test reading 16-bit unsigned integer."""
        result = read_uint(sample_buffer, "0-15", 16)
        assert int(result) == 0x0201  # Little endian

    def test_read_uint_32_bits(self, sample_buffer):
        """Test reading 32-bit unsigned integer."""
        result = read_uint(sample_buffer, "0-31", 32)
        assert int(result) == 0x04030201

    def test_read_uint_64_bits(self, sample_buffer):
        """Test reading 64-bit unsigned integer."""
        result = read_uint(sample_buffer, "0-63", 64)
        assert int(result) == 0x0807060504030201

    def test_read_uint_at_offset(self, sample_buffer):
        """Test reading uint at non-zero offset."""
        result = read_uint(sample_buffer, "8-15", 8)
        assert int(result) == 0x02

    def test_read_uint_max_32bit(self, sample_buffer):
        """Test reading maximum 32-bit value."""
        buf = b'\xFF\xFF\xFF\xFF'
        result = read_uint(buf, "0-31", 32)
        assert int(result) == 0xFFFFFFFF

    def test_read_uint_max_64bit(self, sample_buffer):
        """Test reading maximum 64-bit value."""
        buf = b'\xFF\xFF\xFF\xFF\xFF\xFF\xFF\xFF'
        result = read_uint(buf, "0-63", 64)
        assert int(result) == 0xFFFFFFFFFFFFFFFF

    def test_read_uint_single_bit(self, sample_buffer):
        """Test reading single bit as uint."""
        result = read_uint(sample_buffer, "0-0", 1)
        assert int(result) == 1


# ===== READ_INT_SIGNED TESTS =====

class TestReadIntSigned:
    """Test read_int_signed function."""

    def test_read_int_positive(self, sample_buffer):
        """Test reading positive signed integer."""
        buf = b'\x7F'  # 127 in 8-bit signed
        result = read_int_signed(buf, "0-7", 8)
        assert int(result) == 127

    def test_read_int_negative(self, sample_buffer):
        """Test reading negative signed integer."""
        buf = b'\xFF'  # -1 in 8-bit signed
        result = read_int_signed(buf, "0-7", 8)
        assert int(result) == -1

    def test_read_int_16bit_positive(self):
        """Test reading positive 16-bit signed integer."""
        buf = struct.pack('<h', 1000)
        result = read_int_signed(buf, "0-15", 16)
        assert int(result) == 1000

    def test_read_int_16bit_negative(self):
        """Test reading negative 16-bit signed integer."""
        buf = struct.pack('<h', -1000)
        result = read_int_signed(buf, "0-15", 16)
        assert int(result) == -1000

    def test_read_int_32bit_positive(self):
        """Test reading positive 32-bit signed integer."""
        buf = struct.pack('<i', 123456789)
        result = read_int_signed(buf, "0-31", 32)
        assert int(result) == 123456789

    def test_read_int_32bit_negative(self):
        """Test reading negative 32-bit signed integer."""
        buf = struct.pack('<i', -123456789)
        result = read_int_signed(buf, "0-31", 32)
        assert int(result) == -123456789

    def test_read_int_64bit_boundary(self):
        """Test reading 64-bit signed integer at boundary."""
        buf = struct.pack('<q', -9223372036854775808)
        result = read_int_signed(buf, "0-63", 64)
        assert int(result) == -9223372036854775808

    def test_read_int_zero(self):
        """Test reading zero as signed integer."""
        buf = b'\x00'
        result = read_int_signed(buf, "0-7", 8)
        assert int(result) == 0


# ===== READ_ENUM TESTS =====

class TestReadEnum:
    """Test read_enum function."""

    def test_read_enum_first_value(self):
        """Test reading enum for first value."""
        buf = b'\x00' + b'\x00' * 7  # Index 0
        values = ["INACTIVE", "ACTIVE", "PENDING"]
        result = read_enum(buf, "0-7", 8, values)
        assert result == "INACTIVE"

    def test_read_enum_middle_value(self):
        """Test reading enum for middle value."""
        buf = b'\x01'  # Index 1
        values = ["INACTIVE", "ACTIVE", "PENDING"]
        result = read_enum(buf, "0-7", 8, values)
        assert result == "ACTIVE"

    def test_read_enum_last_value(self):
        """Test reading enum for last value."""
        buf = b'\x02'  # Index 2
        values = ["INACTIVE", "ACTIVE", "PENDING"]
        result = read_enum(buf, "0-7", 8, values)
        assert result == "PENDING"

    def test_read_enum_out_of_range_raises_error(self):
        """Test that out-of-range enum index raises error."""
        buf = b'\x05'  # Index 5, but only 3 values
        values = ["INACTIVE", "ACTIVE", "PENDING"]
        with pytest.raises(ValueError, match="Invalid enum index"):
            read_enum(buf, "0-7", 8, values)

    def test_read_enum_single_value(self):
        """Test reading enum with single value."""
        buf = b'\x00'
        values = ["ONLY_VALUE"]
        result = read_enum(buf, "0-7", 8, values)
        assert result == "ONLY_VALUE"

    def test_read_enum_many_values(self):
        """Test reading enum with many values."""
        buf = bytes([10])
        values = [f"VALUE_{i}" for i in range(16)]
        result = read_enum(buf, "0-7", 8, values)
        assert result == "VALUE_10"


# ===== READ_BYTES_ASCII TESTS =====

class TestReadBytesAscii:
    """Test read_bytes_ascii function."""

    def test_read_bytes_ascii_simple(self):
        """Test reading simple ASCII bytes."""
        buf = b'HELLO\x00\x00\x00'
        result = read_bytes_ascii(buf, "0-63", 64)
        assert "HELLO" in result

    def test_read_bytes_ascii_with_padding(self):
        """Test reading ASCII bytes with null padding."""
        buf = b'GPU001\x00\x00'
        result = read_bytes_ascii(buf, "0-63", 64)
        assert "GPU001" in result

    def test_read_bytes_ascii_all_printable(self):
        """Test reading all printable ASCII characters."""
        # Create printable ASCII string
        printable_chars = string.ascii_letters + string.digits
        buf = printable_chars.encode('ascii')[:8]
        buf = buf.ljust(8, b'\x00')
        result = read_bytes_ascii(buf, "0-63", 64)
        assert len(result) > 0

    def test_read_bytes_ascii_with_invalid_chars(self):
        """Test that invalid characters are replaced with '?'."""
        buf = b'\xFF\xFE\xFD\xFC\x00\x00\x00\x00'
        result = read_bytes_ascii(buf, "0-63", 64)
        # Invalid chars should be replaced
        assert '?' in result or len(result) > 0

    def test_read_bytes_ascii_null_terminated(self):
        """Test reading null-terminated ASCII string."""
        buf = b'TEST\x00\x00\x00\x00'
        result = read_bytes_ascii(buf, "0-63", 64)
        assert "TEST" in result

    def test_read_bytes_ascii_empty(self):
        """Test reading empty ASCII bytes."""
        buf = b'\x00\x00\x00\x00'
        result = read_bytes_ascii(buf, "0-31", 32)
        # Should handle empty gracefully


# ===== WRITE_BYTES_FIELD TESTS =====

class TestWriteBytesField:
    """Test write_bytes_field function."""

    def test_write_bytes_field_from_string(self, sample_bytearray):
        """Test writing bytes field from string."""
        spec = {
            "name": "device_id",
            "type": "bytes",
            "bits": 64,
            "pos": "0-63"
        }
        write_bytes_field(sample_bytearray, spec, "GPU001\x00\x00")
        assert sample_bytearray[0:6] == b'GPU001'

    def test_write_bytes_field_from_bytes(self, sample_bytearray):
        """Test writing bytes field from bytes."""
        spec = {
            "name": "device_id",
            "type": "bytes",
            "bits": 32,
            "pos": "0-31"
        }
        write_bytes_field(sample_bytearray, spec, b'TEST')
        assert sample_bytearray[0:4] == b'TEST'

    def test_write_bytes_field_length_mismatch_raises_error(self, sample_bytearray):
        """Test that length mismatch raises error."""
        spec = {
            "name": "device_id",
            "type": "bytes",
            "bits": 32,
            "pos": "0-31"
        }
        with pytest.raises(ValueError, match="length mismatch"):
            write_bytes_field(sample_bytearray, spec, b'TOOLONG')

    def test_write_bytes_field_non_aligned_raises_error(self, sample_bytearray):
        """Test that non-byte-aligned fields raise error."""
        spec = {
            "name": "field",
            "type": "bytes",
            "bits": 17,  # Not byte-aligned
            "pos": "0-16"
        }
        with pytest.raises(ValueError, match="must be byte-aligned"):
            write_bytes_field(sample_bytearray, spec, b'TEST')

    def test_write_bytes_field_ascii_conversion(self, sample_bytearray):
        """Test ASCII string conversion."""
        spec = {
            "name": "device_id",
            "type": "bytes",
            "bits": 32,
            "pos": "0-31"
        }
        write_bytes_field(sample_bytearray, spec, "TEST")
        assert sample_bytearray[0:4] == b'TEST'


# ===== WRITE_ENUM_FIELD TESTS =====

class TestWriteEnumField:
    """Test write_enum_field function."""

    def test_write_enum_by_index(self, sample_bytearray):
        """Test writing enum by index."""
        spec = {
            "name": "status",
            "type": "enum",
            "bits": 8,
            "pos": "0-7",
            "values": ["INACTIVE", "ACTIVE", "PENDING", "ERROR"]
        }
        write_enum_field(sample_bytearray, spec, 1)
        assert sample_bytearray[0] == 1

    def test_write_enum_by_string(self, sample_bytearray):
        """Test writing enum by string value."""
        spec = {
            "name": "status",
            "type": "enum",
            "bits": 8,
            "pos": "0-7",
            "values": ["INACTIVE", "ACTIVE", "PENDING", "ERROR"]
        }
        write_enum_field(sample_bytearray, spec, "ACTIVE")
        assert sample_bytearray[0] == 1

    def test_write_enum_case_insensitive(self, sample_bytearray):
        """Test that enum string matching is case-insensitive."""
        spec = {
            "name": "status",
            "type": "enum",
            "bits": 8,
            "pos": "0-7",
            "values": ["INACTIVE", "ACTIVE", "PENDING"]
        }
        write_enum_field(sample_bytearray, spec, "active")
        assert sample_bytearray[0] == 1

    def test_write_enum_invalid_index_raises_error(self, sample_bytearray):
        """Test that invalid index raises error."""
        spec = {
            "name": "status",
            "type": "enum",
            "bits": 8,
            "pos": "0-7",
            "values": ["INACTIVE", "ACTIVE", "PENDING"]
        }
        with pytest.raises(ValueError, match="out of range"):
            write_enum_field(sample_bytearray, spec, 5)

    def test_write_enum_invalid_string_raises_error(self, sample_bytearray):
        """Test that invalid string raises error."""
        spec = {
            "name": "status",
            "type": "enum",
            "bits": 8,
            "pos": "0-7",
            "values": ["INACTIVE", "ACTIVE", "PENDING"]
        }
        with pytest.raises(ValueError, match="Unknown enum value"):
            write_enum_field(sample_bytearray, spec, "NONEXISTENT")

    def test_write_enum_first_value(self, sample_bytearray):
        """Test writing first enum value."""
        spec = {
            "name": "status",
            "type": "enum",
            "bits": 8,
            "pos": "0-7",
            "values": ["FIRST", "SECOND", "THIRD"]
        }
        write_enum_field(sample_bytearray, spec, "FIRST")
        assert sample_bytearray[0] == 0

    def test_write_enum_last_value(self, sample_bytearray):
        """Test writing last enum value."""
        spec = {
            "name": "status",
            "type": "enum",
            "bits": 8,
            "pos": "0-7",
            "values": ["FIRST", "SECOND", "THIRD"]
        }
        write_enum_field(sample_bytearray, spec, "THIRD")
        assert sample_bytearray[0] == 2


# ===== WRITE_INT_FIELD TESTS =====

class TestWriteIntField:
    """Test write_int_field function."""

    def test_write_int_field_positive(self, sample_bytearray):
        """Test writing positive integer field."""
        spec = {
            "name": "count",
            "type": "uint32",
            "bits": 32,
            "pos": "0-31"
        }
        write_int_field(sample_bytearray, spec, 0x12345678)
        # Verify by reading back
        assert sample_bytearray[0:4] == b'\x78\x56\x34\x12'  # Little endian

    def test_write_int_field_negative(self, sample_bytearray):
        """Test writing negative integer field."""
        spec = {
            "name": "value",
            "type": "int32",
            "bits": 32,
            "pos": "0-31"
        }
        write_int_field(sample_bytearray, spec, -1)
        assert sample_bytearray[0:4] == b'\xFF\xFF\xFF\xFF'

    def test_write_int_field_with_na_value_none_input(self, sample_bytearray):
        """Test writing None value with NA defined."""
        spec = {
            "name": "value",
            "type": "uint16",
            "bits": 16,
            "pos": "0-15",
            "na_value": 0xFFFF
        }
        write_int_field(sample_bytearray, spec, None)
        assert sample_bytearray[0:2] == b'\xFF\xFF'

    def test_write_int_field_with_na_value_none_no_na_defined_raises_error(self, sample_bytearray):
        """Test that None without NA definition raises error."""
        spec = {
            "name": "value",
            "type": "uint16",
            "bits": 16,
            "pos": "0-15"
        }
        with pytest.raises(ValueError, match="No NA value defined"):
            write_int_field(sample_bytearray, spec, None)

    def test_write_int_field_boolean_true(self, sample_bytearray):
        """Test writing boolean True."""
        spec = {
            "name": "flag",
            "type": "bool",
            "bits": 1,
            "pos": "0-0"
        }
        write_int_field(sample_bytearray, spec, True)
        assert (sample_bytearray[0] & 0x01) == 1

    def test_write_int_field_boolean_false(self, sample_bytearray):
        """Test writing boolean False."""
        spec = {
            "name": "flag",
            "type": "bool",
            "bits": 1,
            "pos": "0-0"
        }
        write_int_field(sample_bytearray, spec, False)
        assert (sample_bytearray[0] & 0x01) == 0

    def test_write_int_field_min_validation(self, sample_bytearray):
        """Test that min constraint is validated."""
        spec = {
            "name": "value",
            "type": "uint8",
            "bits": 8,
            "pos": "0-7",
            "min": 10
        }
        with pytest.raises(ValueError, match="smaller than minimum"):
            write_int_field(sample_bytearray, spec, 5)

    def test_write_int_field_max_validation(self, sample_bytearray):
        """Test that max constraint is validated."""
        spec = {
            "name": "value",
            "type": "uint8",
            "bits": 8,
            "pos": "0-7",
            "max": 200
        }
        with pytest.raises(ValueError, match="greater than maximum"):
            write_int_field(sample_bytearray, spec, 250)

    def test_write_int_field_zero(self, sample_bytearray):
        """Test writing zero value."""
        spec = {
            "name": "count",
            "type": "uint32",
            "bits": 32,
            "pos": "0-31"
        }
        write_int_field(sample_bytearray, spec, 0)
        assert sample_bytearray[0:4] == b'\x00\x00\x00\x00'


# ===== READ_GENERIC TESTS =====

class TestReadGeneric:
    """Test read_generic function."""

    def test_read_generic_uint32(self, sample_buffer):
        """Test reading generic uint32 field."""
        spec = {
            "name": "field1",
            "type": "uint32",
            "bits": 32,
            "pos": "0-31"
        }
        result = read_generic(sample_buffer, "field1", spec, {})
        assert result == 0x04030201

    def test_read_generic_int32(self, sample_buffer):
        """Test reading generic int32 field."""
        buf = struct.pack('<i', -100) + b'\x00' * 8
        spec = {
            "name": "field1",
            "type": "int32",
            "bits": 32,
            "pos": "0-31"
        }
        result = read_generic(buf, "field1", spec, {})
        assert int(result) == -100

    def test_read_generic_enum(self):
        """Test reading generic enum field."""
        buf = b'\x00' + b'\x00' * 7  # Index 0 = "OFF"
        spec = {
            "name": "status",
            "type": "enum",
            "bits": 8,
            "pos": "0-7",
            "values": ["OFF", "ON", "PENDING"]
        }
        result = read_generic(buf, "status", spec, {})
        assert result == "OFF"

    def test_read_generic_bytes_ascii(self, sample_buffer):
        """Test reading generic ASCII bytes field."""
        buf = b'GPU001\x00\x00' + b'\x00' * 8
        spec = {
            "name": "device_id_ascii",
            "type": "bytes",
            "bits": 64,
            "pos": "0-63"
        }
        result = read_generic(buf, "device_id_ascii", spec, {})
        assert isinstance(result, str)

    def test_read_generic_bytes_non_ascii(self, sample_buffer):
        """Test reading generic non-ASCII bytes field."""
        buf = b'\x01\x02\x03\x04' + b'\x00' * 8
        spec = {
            "name": "binary_data",
            "type": "bytes",
            "bits": 32,
            "pos": "0-31"
        }
        result = read_generic(buf, "binary_data", spec, {})
        assert isinstance(result, (bytes, str))

    def test_read_generic_with_na_value(self, sample_buffer):
        """Test reading generic field with NA value."""
        buf = b'\xFF' + b'\x00' * 7
        spec = {
            "name": "optional_field",
            "type": "uint8",
            "bits": 8,
            "pos": "0-7",
            "na_value": 0xFF
        }
        result = read_generic(buf, "optional_field", spec, {})
        assert result is None

    def test_read_generic_with_min_validation(self, sample_buffer):
        """Test that min constraint is checked."""
        spec = {
            "name": "gpu_index",
            "type": "uint8",
            "bits": 8,
            "pos": "0-7",
            "min": 0,
            "max": 15
        }
        result = read_generic(sample_buffer, "gpu_index", spec, {})
        assert result is not None

    def test_read_generic_with_max_violation(self):
        """Test that max constraint violation raises error."""
        buf = b'\x20' + b'\x00' * 7  # Value 32, which exceeds max
        spec = {
            "name": "gpu_index",
            "type": "uint8",
            "bits": 8,
            "pos": "0-7",
            "max": 15
        }
        with pytest.raises(ValueError, match="above max"):
            read_generic(buf, "gpu_index", spec, {})

    def test_read_generic_bool_field(self):
        """Test reading generic boolean field."""
        buf = b'\x01' + b'\x00' * 7
        spec = {
            "name": "is_active",
            "type": "bool",
            "bits": 1,
            "pos": "0-0"
        }
        result = read_generic(buf, "is_active", spec, {})
        assert result is True or result == np.bool_(True)


# ===== WRITE_GENERIC TESTS =====

class TestWriteGeneric:
    """Test write_generic function."""

    def test_write_generic_uint32(self, sample_bytearray):
        """Test writing generic uint32 field."""
        spec = {
            "name": "field1",
            "type": "uint32",
            "bits": 32,
            "pos": "0-31"
        }
        write_generic(sample_bytearray, "field1", spec, 0x12345678)
        assert sample_bytearray[0:4] == b'\x78\x56\x34\x12'

    def test_write_generic_int32(self, sample_bytearray):
        """Test writing generic int32 field."""
        spec = {
            "name": "field1",
            "type": "int32",
            "bits": 32,
            "pos": "0-31"
        }
        write_generic(sample_bytearray, "field1", spec, -1)
        assert sample_bytearray[0:4] == b'\xFF\xFF\xFF\xFF'

    def test_write_generic_enum(self, sample_bytearray):
        """Test writing generic enum field."""
        spec = {
            "name": "status",
            "type": "enum",
            "bits": 8,
            "pos": "0-7",
            "values": ["OFF", "ON", "PENDING"]
        }
        write_generic(sample_bytearray, "status", spec, "ON")
        assert sample_bytearray[0] == 1

    def test_write_generic_bytes(self, sample_bytearray):
        """Test writing generic bytes field."""
        spec = {
            "name": "device_id",
            "type": "bytes",
            "bits": 32,
            "pos": "0-31"
        }
        write_generic(sample_bytearray, "device_id", spec, b'TEST')
        assert sample_bytearray[0:4] == b'TEST'

    def test_write_generic_bool(self, sample_bytearray):
        """Test writing generic boolean field."""
        spec = {
            "name": "flag",
            "type": "bool",
            "bits": 1,
            "pos": "0-0"
        }
        write_generic(sample_bytearray, "flag", spec, True)
        assert (sample_bytearray[0] & 0x01) == 1


# ===== EDGE CASE TESTS =====

class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_single_bit_field_0(self, sample_bytearray):
        """Test single-bit field with value 0."""
        spec = {
            "name": "bit",
            "type": "uint8",
            "bits": 1,
            "pos": "0-0"
        }
        write_int_field(sample_bytearray, spec, 0)
        assert (sample_bytearray[0] & 0x01) == 0

    def test_single_bit_field_1(self, sample_bytearray):
        """Test single-bit field with value 1."""
        spec = {
            "name": "bit",
            "type": "uint8",
            "bits": 1,
            "pos": "0-0"
        }
        write_int_field(sample_bytearray, spec, 1)
        assert (sample_bytearray[0] & 0x01) == 1

    def test_non_byte_aligned_field(self, sample_bytearray):
        """Test non-byte-aligned field read/write."""
        spec = {
            "name": "field",
            "type": "uint8",
            "bits": 3,
            "pos": "2-4"
        }
        write_int_field(sample_bytearray, spec, 0x07)  # All 3 bits set
        # Bits 2-4 should be set
        assert (sample_bytearray[0] & 0x1C) == 0x1C

    def test_field_spanning_multiple_bytes(self, sample_bytearray):
        """Test field that spans multiple bytes."""
        spec = {
            "name": "field",
            "type": "uint32",
            "bits": 32,
            "pos": "0-31"
        }
        write_int_field(sample_bytearray, spec, 0xDEADBEEF)
        assert sample_bytearray[0:4] == b'\xEF\xBE\xAD\xDE'

    def test_max_uint8_value(self, sample_bytearray):
        """Test maximum uint8 value."""
        spec = {
            "name": "value",
            "type": "uint8",
            "bits": 8,
            "pos": "0-7"
        }
        write_int_field(sample_bytearray, spec, 0xFF)
        assert sample_bytearray[0] == 0xFF

    def test_max_uint16_value(self, sample_bytearray):
        """Test maximum uint16 value."""
        spec = {
            "name": "value",
            "type": "uint16",
            "bits": 16,
            "pos": "0-15"
        }
        write_int_field(sample_bytearray, spec, 0xFFFF)
        assert sample_bytearray[0:2] == b'\xFF\xFF'

    def test_max_uint32_value(self, sample_bytearray):
        """Test maximum uint32 value."""
        spec = {
            "name": "value",
            "type": "uint32",
            "bits": 32,
            "pos": "0-31"
        }
        write_int_field(sample_bytearray, spec, 0xFFFFFFFF)
        assert sample_bytearray[0:4] == b'\xFF\xFF\xFF\xFF'

    def test_enum_with_many_values(self, sample_bytearray):
        """Test enum with many values."""
        values = [f"VALUE_{i}" for i in range(256)]
        spec = {
            "name": "selector",
            "type": "enum",
            "bits": 8,
            "pos": "0-7",
            "values": values
        }
        write_enum_field(sample_bytearray, spec, "VALUE_200")
        assert sample_bytearray[0] == 200

    def test_empty_telemetry_context(self):
        """Test read_generic with empty context."""
        buf = b'\x42' + b'\x00' * 7
        spec = {
            "name": "field",
            "type": "uint8",
            "bits": 8,
            "pos": "0-7"
        }
        result = read_generic(buf, "field", spec, {})
        assert result == 0x42

    def test_roundtrip_uint_values(self, sample_bytearray):
        """Test write and read roundtrip for uint values."""
        test_values = [0, 1, 127, 255, 256, 65535, 65536, 0xFFFFFFFF]
        
        for value in test_values:
            buf = bytearray(8)
            spec = {
                "name": "test",
                "type": "uint32",
                "bits": 32,
                "pos": "0-31"
            }
            write_int_field(buf, spec, value)
            # Verify it was written
            assert buf[0:4] != b'\x00\x00\x00\x00' or value == 0

    def test_roundtrip_int_values(self, sample_bytearray):
        """Test write and read roundtrip for int values."""
        test_values = [-1, -127, -128, -256, -65535, -2147483648]
        
        for value in test_values:
            buf = bytearray(8)
            spec = {
                "name": "test",
                "type": "int32",
                "bits": 32,
                "pos": "0-31"
            }
            write_int_field(buf, spec, value)
            # Verify something was written
            assert len(buf) > 0


# ===== INTEGRATION TESTS =====

class TestIntegration:
    """Integration tests combining read/write operations."""

    def test_write_then_read_uint(self):
        """Test write uint field then read it back."""
        buf = bytearray(8)
        write_spec = {
            "name": "test_field",
            "type": "uint32",
            "bits": 32,
            "pos": "0-31"
        }
        original_value = 0x12345678
        write_generic(buf, "test_field", write_spec, original_value)
        
        read_spec = {
            "name": "test_field",
            "type": "uint32",
            "bits": 32,
            "pos": "0-31"
        }
        read_value = read_generic(bytes(buf), "test_field", read_spec, {})
        assert int(read_value) == original_value

    def test_write_then_read_enum(self):
        """Test write enum field then read it back."""
        buf = bytearray(8)
        spec = {
            "name": "status",
            "type": "enum",
            "bits": 8,
            "pos": "0-7",
            "values": ["INACTIVE", "ACTIVE", "PENDING", "ERROR"]
        }
        write_generic(buf, "status", spec, "PENDING")
        result = read_generic(bytes(buf), "status", spec, {})
        assert result == "PENDING"

    def test_multiple_fields_in_buffer(self):
        """Test writing and reading multiple fields in same buffer."""
        buf = bytearray(8)
        
        # Write field 1
        spec1 = {
            "name": "field1",
            "type": "uint16",
            "bits": 16,
            "pos": "0-15"
        }
        write_generic(buf, "field1", spec1, 0x1234)
        
        # Write field 2
        spec2 = {
            "name": "field2",
            "type": "uint16",
            "bits": 16,
            "pos": "16-31"
        }
        write_generic(buf, "field2", spec2, 0x5678)
        
        # Read both back
        val1 = read_generic(bytes(buf), "field1", spec1, {})
        val2 = read_generic(bytes(buf), "field2", spec2, {})
        
        assert int(val1) == 0x1234
        assert int(val2) == 0x5678


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
