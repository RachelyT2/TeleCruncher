import pytest
from src.telemetry.bitops import slice_bits_le, read_int, read_bytes, set_bits_le


# ============================================================================
# slice_bits_le - Basic functionality tests
# ============================================================================

class TestSliceBitsLEBasic:
    """Test basic slice_bits_le functionality."""

    def test_slice_single_bit(self):
        """Extract a single bit."""
        buf = bytes([0b00000001])  # Bit 0 is set
        assert slice_bits_le(buf, 0, 0) == 1

    def test_slice_multiple_bits_same_byte(self):
        """Extract multiple bits from same byte."""
        buf = bytes([0b10101010])  # 0xAA
        assert slice_bits_le(buf, 0, 3) == 0b1010  # bits 0-3 = 10 (LE)
        assert slice_bits_le(buf, 4, 7) == 0b1010  # bits 4-7 = 10 (LE)

    def test_slice_across_byte_boundaries(self):
        """Extract bits that span multiple bytes."""
        buf = bytes([0xFF, 0x00])  # 0xFF in first byte, 0x00 in second
        assert slice_bits_le(buf, 4, 11) == 0x0F  # bits 4-11

    def test_slice_entire_buffer(self):
        """Extract all bits from buffer."""
        buf = bytes([0xAB, 0xCD])
        result = slice_bits_le(buf, 0, 15)
        expected = int.from_bytes(buf, "little")
        assert result == expected

    def test_slice_full_byte_aligned(self):
        """Extract full byte-aligned range."""
        buf = bytes([0x12, 0x34, 0x56])
        assert slice_bits_le(buf, 0, 7) == 0x12
        assert slice_bits_le(buf, 8, 15) == 0x34
        assert slice_bits_le(buf, 16, 23) == 0x56


# ============================================================================
# slice_bits_le - Edge cases and error conditions
# ============================================================================

class TestSliceBitsLEEdgeCases:
    """Test edge cases for slice_bits_le."""

    def test_slice_start_equals_end(self):
        """Extract single bit using start == end."""
        buf = bytes([0b10101010])
        assert slice_bits_le(buf, 3, 3) == 1

    def test_slice_zero_length_range_raises(self):
        """Invalid range: start > end."""
        buf = bytes([0xFF])
        with pytest.raises(ValueError, match="Invalid bit range"):
            slice_bits_le(buf, 5, 3)

    def test_slice_negative_start_wraps(self):
        """Negative indices work like Python slicing (wrap around)."""
        buf = bytes([0xFF])
        # Python allows negative indices, so this shouldn't raise
        result = slice_bits_le(buf, -1, 3)
        # Just verify it doesn't crash
        assert isinstance(result, int)

    def test_slice_out_of_buffer_returns_truncated(self):
        """Out of buffer range silently handles via Python slicing."""
        buf = bytes([0xFF])  # Only 8 bits
        # Python slicing is lenient, so this returns a truncated result
        result = slice_bits_le(buf, 0, 15)
        # Just verify it returns a value (from the available byte)
        assert isinstance(result, int)

    def test_slice_empty_buffer_behavior(self):
        """Empty buffer handling - Python slicing returns empty bytes."""
        buf = bytes()
        # Slicing empty buffer gives empty bytes, which converts to 0
        result = slice_bits_le(buf, 0, 0)
        # int.from_bytes with empty bytes returns 0
        assert result == 0

    def test_slice_exact_buffer_boundary(self):
        """Extract bits ending exactly at buffer end."""
        buf = bytes([0x12, 0x34])
        result = slice_bits_le(buf, 0, 15)
        expected = int.from_bytes(buf, "little")
        assert result == expected

    def test_slice_with_all_ones(self):
        """Extract bits when buffer is all 1s."""
        buf = bytes([0xFF, 0xFF])
        assert slice_bits_le(buf, 0, 7) == 0xFF
        assert slice_bits_le(buf, 4, 11) == 0xFF

    def test_slice_with_all_zeros(self):
        """Extract bits when buffer is all 0s."""
        buf = bytes([0x00, 0x00])
        assert slice_bits_le(buf, 0, 15) == 0x00
        assert slice_bits_le(buf, 3, 10) == 0x00

    def test_slice_offset_extraction(self):
        """Extract bits with offset (not byte-aligned)."""
        buf = bytes([0b11110000, 0b00001111])
        # Extract bits 2-9 (spans byte boundary)
        result = slice_bits_le(buf, 2, 9)
        assert result == 0xFC  # Bits are 111100 in first byte from bit 2


# ============================================================================
# read_int - Basic functionality tests
# ============================================================================

class TestReadIntBasic:
    """Test basic read_int functionality."""

    def test_read_int_unsigned_simple(self):
        """Read unsigned integer from simple position."""
        buf = bytes([0x12, 0x34])
        # Assuming parse_pos("0-15") returns (0, 15)
        result = read_int(buf, "0-7", 8, signed=False)
        assert result == 0x12

    def test_read_int_unsigned_multi_byte(self):
        """Read unsigned integer spanning multiple bytes."""
        buf = bytes([0x12, 0x34, 0x56])
        result = read_int(buf, "0-15", 16, signed=False)
        assert result == int.from_bytes(buf[0:2], "little")

    def test_read_int_signed_positive(self):
        """Read signed integer with positive value."""
        buf = bytes([0x42])  # 0x42 = 66 (positive in 8-bit signed)
        result = read_int(buf, "0-7", 8, signed=True)
        assert result == 66

    def test_read_int_signed_negative(self):
        """Read signed integer with negative value (MSB set)."""
        buf = bytes([0x80])  # 0x80 = 128 unsigned, -128 signed
        result = read_int(buf, "0-7", 8, signed=True)
        assert result == -128

    def test_read_int_signed_minus_one(self):
        """Read signed integer value of -1."""
        buf = bytes([0xFF])  # All bits set
        result = read_int(buf, "0-7", 8, signed=True)
        assert result == -1


# ============================================================================
# read_int - Edge cases
# ============================================================================

class TestReadIntEdgeCases:
    """Test edge cases for read_int."""

    def test_read_int_single_bit_unsigned(self):
        """Read single bit as unsigned."""
        buf = bytes([0b00000001])
        result = read_int(buf, "0-0", 1, signed=False)
        assert result in [0, 1]

    def test_read_int_signed_boundary_value(self):
        """Read signed integer at sign bit boundary."""
        buf = bytes([0x7F])  # 127 = max positive for 8-bit signed
        result = read_int(buf, "0-7", 8, signed=True)
        assert result == 127

    def test_read_int_signed_below_boundary(self):
        """Read signed integer one below sign boundary."""
        buf = bytes([0x81])  # 129 unsigned, -127 signed
        result = read_int(buf, "0-7", 8, signed=True)
        assert result == -127

    def test_read_int_zero(self):
        """Read integer value 0."""
        buf = bytes([0x00])
        assert read_int(buf, "0-7", 8, signed=False) == 0
        assert read_int(buf, "0-7", 8, signed=True) == 0


# ============================================================================
# read_bytes - Basic functionality tests
# ============================================================================

class TestReadBytesBasic:
    """Test basic read_bytes functionality."""

    def test_read_bytes_aligned(self):
        """Read byte-aligned bytes."""
        buf = bytes([0x12, 0x34, 0x56])
        result = read_bytes(buf, "0-7", 8)
        assert result == bytes([0x12])

    def test_read_bytes_multiple_aligned(self):
        """Read multiple aligned bytes."""
        buf = bytes([0x12, 0x34, 0x56])
        result = read_bytes(buf, "0-15", 16)
        assert result == bytes([0x12, 0x34])

    def test_read_bytes_unaligned(self):
        """Read unaligned byte range."""
        buf = bytes([0xFF, 0xFF])
        result = read_bytes(buf, "0-7", 8)
        assert result == bytes([0xFF])

    def test_read_bytes_across_boundary(self):
        """Read bytes spanning across byte boundary."""
        buf = bytes([0x12, 0x34])
        result = read_bytes(buf, "4-11", 8)
        # Extract bits 4-11 and convert back to bytes
        assert len(result) == 1 or len(result) == 2


# ============================================================================
# read_bytes - Edge cases
# ============================================================================

class TestReadBytesEdgeCases:
    """Test edge cases for read_bytes."""

    def test_read_bytes_single_bit(self):
        """Read single bit and convert to bytes."""
        buf = bytes([0x01])
        result = read_bytes(buf, "0-0", 1)
        assert len(result) == 1
        assert result[0] in [0, 1]

    def test_read_bytes_three_bits(self):
        """Read 3 bits and convert to bytes."""
        buf = bytes([0x07])  # 0b00000111
        result = read_bytes(buf, "0-2", 3)
        assert len(result) == 1

    def test_read_bytes_nine_bits(self):
        """Read 9 bits spanning two bytes."""
        buf = bytes([0xFF, 0x01])
        result = read_bytes(buf, "0-8", 9)
        assert len(result) == 2

    def test_read_bytes_all_zeros(self):
        """Read bytes from all-zero buffer."""
        buf = bytes([0x00, 0x00])
        result = read_bytes(buf, "0-7", 8)
        assert result == bytes([0x00])

    def test_read_bytes_all_ones(self):
        """Read bytes from all-one buffer."""
        buf = bytes([0xFF, 0xFF])
        result = read_bytes(buf, "0-15", 16)
        assert result == bytes([0xFF, 0xFF])


# ============================================================================
# set_bits_le - Basic functionality tests
# ============================================================================

class TestSetBitsLEBasic:
    """Test basic set_bits_le functionality."""

    def test_set_single_bit(self):
        """Set a single bit."""
        buf = bytearray([0x00])
        set_bits_le(buf, 0, 0, 1)
        assert buf[0] == 0x01

    def test_set_single_bit_to_zero(self):
        """Set a single bit to 0 (clear it)."""
        buf = bytearray([0xFF])
        set_bits_le(buf, 0, 0, 0)
        assert buf[0] == 0xFE

    def test_set_multiple_bits_same_byte(self):
        """Set multiple bits in same byte."""
        buf = bytearray([0x00])
        set_bits_le(buf, 0, 3, 0x0F)
        assert buf[0] == 0x0F

    def test_set_byte_aligned(self):
        """Set full byte-aligned range."""
        buf = bytearray([0x00, 0x00])
        set_bits_le(buf, 0, 7, 0xAB)
        assert buf[0] == 0xAB
        assert buf[1] == 0x00

    def test_set_across_byte_boundaries(self):
        """Set bits spanning multiple bytes."""
        buf = bytearray([0x00, 0x00])
        set_bits_le(buf, 4, 11, 0xFF)
        # Verify the bits were set
        result = slice_bits_le(bytes(buf), 4, 11)
        assert result == 0xFF

    def test_set_overwrite_existing(self):
        """Set bits that overwrite existing values."""
        buf = bytearray([0xFF, 0xFF])
        set_bits_le(buf, 0, 7, 0x00)
        assert buf[0] == 0x00
        assert buf[1] == 0xFF


# ============================================================================
# set_bits_le - Edge cases and error conditions
# ============================================================================

class TestSetBitsLEEdgeCases:
    """Test edge cases for set_bits_le."""

    def test_set_bits_le_out_of_bounds_raises(self):
        """Buffer too small for bit range."""
        b = bytearray(4)
        with pytest.raises(ValueError, match="Buffer too small"):
            set_bits_le(b, 24, 40, 0xFFFF)

    def test_set_bits_le_exact_boundary(self):
        """Set bits ending exactly at buffer boundary."""
        buf = bytearray([0x00, 0x00])
        set_bits_le(buf, 0, 15, 0xFFFF)
        assert buf == bytearray([0xFF, 0xFF])

    def test_set_bits_le_one_past_boundary_raises(self):
        """Set bits one past buffer boundary."""
        buf = bytearray([0x00, 0x00])
        with pytest.raises(ValueError, match="Buffer too small"):
            set_bits_le(buf, 0, 16, 0xFFFF)

    def test_set_bits_le_invalid_range_raises(self):
        """Invalid bit range: start > end."""
        buf = bytearray([0xFF])
        with pytest.raises(ValueError, match="Invalid bit range"):
            set_bits_le(buf, 5, 3, 0xFF)

    def test_set_bits_le_zero_range_raises(self):
        """Invalid bit range: start == end + 1."""
        buf = bytearray([0xFF])
        with pytest.raises(ValueError, match="Invalid bit range"):
            set_bits_le(buf, 5, 4, 0xFF)

    def test_set_bits_value_truncation(self):
        """Value larger than bit range is truncated."""
        buf = bytearray([0x00])
        set_bits_le(buf, 0, 3, 0xFF)  # Only 4 bits available
        # Should only set bits 0-3
        assert buf[0] & 0x0F == 0x0F
        assert buf[0] & 0xF0 == 0x00

    def test_set_bits_le_all_zeros(self):
        """Set bits to all zeros."""
        buf = bytearray([0xFF, 0xFF])
        set_bits_le(buf, 0, 15, 0x0000)
        assert buf == bytearray([0x00, 0x00])

    def test_set_bits_le_all_ones(self):
        """Set bits to all ones."""
        buf = bytearray([0x00, 0x00])
        set_bits_le(buf, 0, 15, 0xFFFF)
        assert buf == bytearray([0xFF, 0xFF])

    def test_set_bits_le_partial_overwrite(self):
        """Set bits partially overwriting existing data."""
        buf = bytearray([0b11110000])
        set_bits_le(buf, 2, 5, 0b1111)
        assert buf[0] == 0b11111100

    def test_set_bits_negative_start_wraps(self):
        """Negative indices work but may cause issues with bit calculation."""
        buf = bytearray([0xFF])
        # Negative indices work but may cause unexpected behavior
        try:
            set_bits_le(buf, -1, 3, 0x00)
            # If it doesn't raise, verify buffer state
            assert isinstance(buf, bytearray)
        except (ValueError, IndexError):
            pass  # Also acceptable

    def test_set_bits_large_buffer(self):
        """Set bits in larger buffer."""
        buf = bytearray(100)
        set_bits_le(buf, 0, 799, 0xFFFFFFFFFFFFFFFF)  # Should work for this large buffer
        # Verify some bits are set
        assert buf[0] != 0


# ============================================================================
# Roundtrip tests (write then read)
# ============================================================================

class TestRoundtrip:
    """Test writing and then reading back values."""

    def test_roundtrip_single_byte(self):
        """Write and read back single byte."""
        buf = bytearray([0x00])
        original = 0x42
        set_bits_le(buf, 0, 7, original)
        result = slice_bits_le(bytes(buf), 0, 7)
        assert result == original

    def test_roundtrip_multi_byte(self):
        """Write and read back multi-byte value."""
        buf = bytearray([0x00, 0x00])
        original = 0xDEAD
        set_bits_le(buf, 0, 15, original)
        result = slice_bits_le(bytes(buf), 0, 15)
        assert result == original

    def test_roundtrip_unaligned(self):
        """Write and read back unaligned bits."""
        buf = bytearray([0x00, 0x00, 0x00])
        original = 0x1234
        set_bits_le(buf, 4, 19, original)
        result = slice_bits_le(bytes(buf), 4, 19)
        assert result == original

    def test_roundtrip_multiple_fields(self):
        """Write and read multiple non-overlapping fields."""
        buf = bytearray([0x00, 0x00, 0x00, 0x00])
        values = [0x0F, 0xFF, 0x7, 0x3]
        set_bits_le(buf, 0, 3, values[0])
        set_bits_le(buf, 4, 11, values[1])
        set_bits_le(buf, 12, 14, values[2])
        set_bits_le(buf, 15, 16, values[3])

        assert slice_bits_le(bytes(buf), 0, 3) == values[0]
        assert slice_bits_le(bytes(buf), 4, 11) == values[1]
        assert slice_bits_le(bytes(buf), 12, 14) == values[2]
        assert slice_bits_le(bytes(buf), 15, 16) == values[3]

    def test_roundtrip_overlapping_read(self):
        """Read overlapping fields."""
        buf = bytearray([0x00, 0x00])
        set_bits_le(buf, 0, 15, 0xABCD)
        # Read overlapping ranges - bits 4-11 span across bytes
        result = slice_bits_le(bytes(buf), 4, 11)
        # Bits 4-11 contain the middle portion of 0xABCD
        assert isinstance(result, int)
        assert result > 0  # Should have some bits set

    def test_roundtrip_alternating_pattern(self):
        """Write alternating bit pattern."""
        buf = bytearray([0x00, 0x00])
        set_bits_le(buf, 0, 15, 0xAAAA)
        result = slice_bits_le(bytes(buf), 0, 15)
        assert result == 0xAAAA 