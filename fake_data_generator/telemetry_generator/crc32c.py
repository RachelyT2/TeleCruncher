"""
CRC32C (Castagnoli) implementation with fast native fallback - FIXED
"""
import warnings

_POLY = 0x1EDC6F41

try:
    import google_crc32c

    def crc32c(data: bytes, init: int = 0xFFFFFFFF) -> int:
        """Compute CRC32C using fast native implementation."""
        # google_crc32c.value() doesn't take init parameter, it always uses 0xFFFFFFFF
        return google_crc32c.value(data)

except ImportError:
    # Fallback to pure Python implementation (slower)
    warnings.warn(
        "google-crc32c not installed, using slower Python fallback. "
        "For production, install google-crc32c for better performance.",
        RuntimeWarning
    )

    def _gen_table():
        t = []
        for i in range(256):
            x = i
            for _ in range(8):
                x = (x >> 1) ^ _POLY if (x & 1) else (x >> 1)
            t.append(x & 0xFFFFFFFF)
        return tuple(t)

    _TABLE = _gen_table()

    def crc32c(data: bytes, init: int = 0xFFFFFFFF) -> int:
        """Compute CRC32C using pure Python table (slower)."""
        c = init
        for b in data:
            c = _TABLE[(c ^ b) & 0xFF] ^ (c >> 8)
        return (~c) & 0xFFFFFFFF


def verify_crc32c_installation():
    """Verify CRC32C is working correctly"""
    test_data = b"hello world"
    expected = 0xC99465AA  # CORRECT CRC32C value for "hello world"
    
    try:
        result = crc32c(test_data)
        return result == expected
    except Exception:
        return False


def get_crc32c_implementation():
    """Get information about which CRC32C implementation is being used"""
    try:
        import google_crc32c
        return "native (google-crc32c)"
    except ImportError:
        return "python fallback"