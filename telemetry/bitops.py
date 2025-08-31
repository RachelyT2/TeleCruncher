from .schema import parse_pos

def slice_bits_le(buf: bytes, start_bit: int, end_bit: int) -> int:
    bit_len = end_bit - start_bit + 1
    if bit_len <= 0: return 0
    first_byte, last_byte = start_bit // 8, end_bit // 8
    offset = start_bit % 8
    chunk = buf[first_byte:last_byte+1]
    val = int.from_bytes(chunk, "little")
    val >>= offset
    return val & ((1 << bit_len) - 1)

def read_int(buf: bytes, pos: str, bits: int, signed: bool=False) -> int:
    raw = slice_bits_le(buf, *parse_pos(pos))
    if not signed: return raw
    sign_bit = 1 << (bits - 1)
    return raw - (1 << bits) if (raw & sign_bit) else raw

def read_bytes(buf: bytes, pos: str, bits: int) -> bytes:
    s, e = parse_pos(pos)
    if s % 8 == 0 and bits % 8 == 0:
        start, ln = s // 8, bits // 8
        return buf[start:start+ln]
    val = slice_bits_le(buf, s, e)
    return val.to_bytes((bits + 7)//8, "little")

def set_bits_le(buf: bytearray, start_bit: int, end_bit: int, value: int):
    bit_len = end_bit - start_bit + 1
    v = value & ((1 << bit_len) - 1)
    for i in range(bit_len):
        b_idx = (start_bit + i) // 8
        bit_in = (start_bit + i) % 8
        if (v >> i) & 1: buf[b_idx] |= (1 << bit_in)
        else:            buf[b_idx] &= ~(1 << bit_in)
