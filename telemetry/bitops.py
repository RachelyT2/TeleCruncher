from .schema import parse_pos

def slice_bits_le(buf: bytes, start_bit: int, end_bit: int) -> int:
    """Return integer value of bits from start_bit to end_bit (LE)."""
    bit_len = end_bit - start_bit + 1
    if bit_len <= 0:
        raise ValueError(f"Invalid bit range: start={start_bit}, end={end_bit}")
    first_byte, last_byte = start_bit // 8, end_bit // 8
    offset = start_bit % 8
    chunk = buf[first_byte:last_byte+1]
    val = int.from_bytes(chunk, "little")
    val >>= offset
    return val & ((1 << bit_len) - 1)

def read_int(buf: bytes, pos: str, bits: int, signed: bool=False) -> int:
    """Read an integer from buffer at given position and bit length."""
    raw = slice_bits_le(buf, *parse_pos(pos))
    if not signed:
        return raw
    sign_bit = 1 << (bits - 1)
    return raw - (1 << bits) if (raw & sign_bit) else raw

def read_bytes(buf: bytes, pos: str, bits: int) -> bytes:
    """Extract bytes from buffer for given bit range."""
    s, e = parse_pos(pos)
    if s % 8 == 0 and bits % 8 == 0:
        start, ln = s // 8, bits // 8
        return buf[start:start+ln]
    val = slice_bits_le(buf, s, e)
    return val.to_bytes((bits + 7)//8, "little")

def set_bits_le(buf: bytearray, start_bit: int, end_bit: int, value: int):
    """Set bits in buffer from start_bit to end_bit to given value (LE)."""
    bit_len = end_bit - start_bit + 1
    if bit_len <= 0:
        raise ValueError(f"Invalid bit range: start={start_bit}, end={end_bit}")

    max_byte = end_bit // 8
    if max_byte >= len(buf):
        raise ValueError(f"Buffer too small for bit range {start_bit}-{end_bit}")

    v = value & ((1 << bit_len) - 1)
    for i in range(bit_len):
        b_idx = (start_bit + i) // 8
        bit_in = (start_bit + i) % 8
        if (v >> i) & 1:
            buf[b_idx] |= (1 << bit_in)
        else:
            buf[b_idx] &= ~(1 << bit_in)