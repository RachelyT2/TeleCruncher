# import warnings

# _POLY = 0x1EDC6F41

# try:
#     import google_crc32c

#     def crc32c(data: bytes, init: int = 0xFFFFFFFF) -> int:
#         """Compute CRC32C using fast native implementation."""
#         return google_crc32c.value(data)

# except ImportError:
#     # Fallback to pure Python implementation (slower)
#     warnings.warn(
#         "google-crc32c not installed, using slower Python fallback. "
#         "For production, install google-crc32c for better performance.",
#         RuntimeWarning
#     )

#     def _gen_table():
#         t = []
#         for i in range(256):
#             x = i
#             for _ in range(8):
#                 x = (x >> 1) ^ _POLY if (x & 1) else (x >> 1)
#             t.append(x & 0xFFFFFFFF)
#         return tuple(t)

#     _TABLE = _gen_table()

#     def crc32c(data: bytes, init: int = 0xFFFFFFFF) -> int:
#         """Compute CRC32C using pure Python table (slower)."""
#         c = init
#         for b in data:
#             c = _TABLE[(c ^ b) & 0xFF] ^ (c >> 8)
#         return (~c) & 0xFFFFFFFF
