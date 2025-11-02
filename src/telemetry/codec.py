"""
Telemetry Codec Module - Optimized Version
============================================
High-performance codec for encoding/decoding telemetry packets.

Key Optimizations:
- Schema caching for fast repeated access
- Multiprocessing support for large batches
- Smart decode strategy (single-thread vs multiprocessing)
- Pre-computed field mappings
"""

from dataclasses import dataclass
from typing import Dict, Any, Optional, List, Tuple, Callable
import threading
import logging
import json
from multiprocessing import Pool, cpu_count

from src.telemetry.schema_loader import SCHEMA_ROUTES
from .schema import get_schema, parse_pos, META_KEYS
from .crc32c import crc32c
from .types import read_generic, interpret_value_by_type, read_uint, write_generic
from .bitops import set_bits_le

# ----- LOGGING -----
logger = logging.getLogger(__name__)

# ----- CONSTANTS -----
VALUE_BITS_KEY = "value_bits"
VALUE_TYPE_KEY = "value_type"

# ----- DYNAMIC INTERPRETERS -----
INTERPRETERS: Dict[str, Callable[[Any], Any]] = {
    "int": int,
    "float": float,
    "str": str,
}


@dataclass
class DecodeResult:
    """Result of a decode operation."""
    ok: bool
    data: Dict[str, Any]
    error: Optional[str] = None


# ===== SCHEMA CACHE (thread-safe) =====
_SCHEMA_CACHE: Dict[Tuple[str, tuple], Dict[str, Any]] = {}
_SCHEMA_CACHE_LOCK = threading.Lock()


def get_cached_schema(schema_path: str, required_keys: tuple = ()) -> Dict[str, Any]:
    """
    Get schema from cache or load it (thread-safe).
    
    Args:
        schema_path: Path to schema file
        required_keys: Required keys to validate in schema
    
    Returns:
        Loaded schema dictionary
    """
    cache_key = (schema_path, required_keys)
    
    # Fast path: check cache without lock
    if cache_key in _SCHEMA_CACHE:
        return _SCHEMA_CACHE[cache_key]
    
    # Slow path: load schema with lock
    with _SCHEMA_CACHE_LOCK:
        # Double-check after acquiring lock
        if cache_key not in _SCHEMA_CACHE:
            _SCHEMA_CACHE[cache_key] = get_schema(schema_path, required_keys)
        return _SCHEMA_CACHE[cache_key]


# ===== GLOBAL FUNCTION FOR MULTIPROCESSING =====
def _decode_single_packet(buf: bytes) -> DecodeResult:
    """
    Decode a single packet (for multiprocessing).
    Each process creates its own codec instance.
    """
    try:
        if len(buf) < 1:
            return DecodeResult(False, {}, "Buffer too short to read schema_id")
        
        schema_id = read_uint(buf, "0-7", 8)
        schema = SCHEMA_ROUTES.get(schema_id)
        
        if not schema:
            return DecodeResult(False, {}, f"Unknown schema_id: {schema_id}")
        
        # Create codec on-the-fly (each process has its own)
        codec = TelemetryCodec(schema["source_schema_path"])
        result = codec.decode_packet(buf)
        
        if result.ok:
            result.data["_schema_id"] = schema_id
        
        return result
        
    except Exception as e:
        logger.error(f"Error in _decode_single_packet: {e}", exc_info=True)
        return DecodeResult(False, {}, f"Exception in decode: {e}")


class TelemetryCodec:
    """
    Codec for encoding and decoding telemetry messages based on a schema.
    
    Optimized for high-performance batch processing with caching.
    """

    # Class-level cache for codecs by schema_id (for single-threaded use)
    _codec_cache: Dict[int, 'TelemetryCodec'] = {}
    _cache_lock = threading.Lock()

    def __init__(self, schema_path: Optional[str] = None):
        """
        Initialize codec with schema.
        
        Args:
            schema_path: Path to schema file
        """
        self.schema = get_schema(schema_path)

        if str(self.schema.get("endianness", "")).lower() != "little":
            raise ValueError("Only little-endian schemas are supported")

        # Pre-compute sorted fields and allowed fields once
        self._sorted_fields: List[Tuple[str, Dict[str, Any]]] = self._iter_fields_sorted(self.schema)
        self._allowed_fields: set = {name for name, _ in self._sorted_fields}
        
        # Pre-compute validation settings
        self._validation_crc = self.schema.get("validation", {}).get("crc32c")
        self._total_bytes = (int(self.schema["total_bits"]) + 7) // 8

    # ----- DYNAMIC INTERPRETER REGISTRATION -----
    @classmethod
    def register_interpreter(cls, type_name: str, func: Callable[[Any], Any]) -> None:
        """Register a custom interpreter for a dynamic type."""
        INTERPRETERS[type_name] = func

    @classmethod
    def clear_cache(cls) -> None:
        """Clear all caches. Useful for testing or memory management."""
        with cls._cache_lock:
            cls._codec_cache.clear()
        with _SCHEMA_CACHE_LOCK:
            _SCHEMA_CACHE.clear()

    # ----- INTERNAL METHODS -----
    @staticmethod
    def _iter_fields_sorted(schema: Dict[str, Any]) -> List[Tuple[str, Dict[str, Any]]]:
        """Return all real fields in order of starting bit."""
        return [
            (k, v)
            for k, v, _ in sorted(
                (
                    (k, v, parse_pos(v["pos"])[0])
                    for k, v in schema.items()
                    if k not in META_KEYS
                    and isinstance(v, dict)
                    and all(x in v for x in ("type", "bits", "pos"))
                ),
                key=lambda t: t[2]
            )
        ]

    @staticmethod
    def _validate_crc(buf: bytes, schema: Dict[str, Any]) -> Optional[str]:
        """Validate CRC32C checksum."""
        val = schema.get("validation", {}).get("crc32c")
        if not val:
            return None

        rng = val["range_bits"]
        field = val["field"]
        s, e = parse_pos(rng)

        if s != 0:
            return f"CRC32C range must start at bit 0, got {rng}"

        crc_input = buf[: (e // 8) + 1]
        comp = crc32c(crc_input)

        field_spec = schema[field]
        pkt_crc = read_uint(buf, field_spec["pos"], field_spec["bits"])

        if comp != pkt_crc:
            return f"CRC32C mismatch: computed=0x{comp:08X}, packet=0x{pkt_crc:08X}"

        return None
    
    @staticmethod
    def convert(
        source_schema_path: Optional[str] = None,
        target_schema_path: Optional[str] = None,
        data: Dict[str, Any] = None
    ) -> Tuple[Dict[str, Any], Optional[str]]:
        """
        Convert data from one schema format to another using cached schemas.
        
        Args:
            source_schema_path: Path to source schema
            target_schema_path: Path to target schema
            data: Data to convert
        
        Returns:
            Tuple of (converted_data, table_name)
        """
        if data is None:
            data = {}

        try:
            # Use cached schema loading for performance
            source_schema = get_cached_schema(source_schema_path, ("type", "bits", "pos"))
            target_schema = get_cached_schema(target_schema_path, ("type",))

            # Extract valid fields (exclude META_KEYS)
            source_fields = {k for k, v in source_schema.items() if k not in META_KEYS}
            target_fields = {k for k, v in target_schema.items() if k not in META_KEYS}

            # Validate data fields against source schema
            data_fields = set(data.keys())
            invalid_fields = data_fields - source_fields
            if invalid_fields:
                raise ValueError(f"Data contains fields not in source schema: {invalid_fields}")

            # Find common fields and convert
            common_fields = source_fields & target_fields
            converted_data = {field: data[field] for field in common_fields if field in data}

            table_name = target_schema.get("schema_name")

            return converted_data, table_name

        except FileNotFoundError as e:
            logger.error(f"Schema file not found: {e}")
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in schema file: {e}")
        except Exception as e:
            logger.error(f"Unexpected error during conversion: {e}", exc_info=True)

        return {}, None

    # ----- PUBLIC API -----
    def decode_packet(self, buf: bytes) -> DecodeResult:
        """
        Decode buffer according to schema.
        
        Args:
            buf: Raw packet bytes
        
        Returns:
            DecodeResult with decoded data or error
        """
        try:
            if len(buf) < self._total_bytes:
                return DecodeResult(False, {}, f"Buffer too short: {len(buf)} < {self._total_bytes}")

            if self._validation_crc:
                err = self._validate_crc(buf, self.schema)
                if err:
                    return DecodeResult(False, {}, err)

            ctx: Dict[str, Any] = {}
            
            for name, spec in self._sorted_fields:
                ctx[name] = read_generic(buf, name, spec, ctx)

            if VALUE_BITS_KEY in ctx and VALUE_TYPE_KEY in ctx:
                type_name = str(ctx[VALUE_TYPE_KEY])
                interpreter = INTERPRETERS.get(type_name)
                if interpreter:
                    ctx[VALUE_BITS_KEY] = interpreter(ctx[VALUE_BITS_KEY])
                else:
                    ctx[VALUE_BITS_KEY] = interpret_value_by_type(ctx[VALUE_BITS_KEY], type_name)

            extra_fields = set(ctx) - self._allowed_fields
            if extra_fields:
                return DecodeResult(False, ctx, f"Extra fields found in decoded data: {extra_fields}")

            missing_fields = self._allowed_fields - set(ctx)
            if missing_fields:
                return DecodeResult(False, ctx, f"Missing required fields: {missing_fields}")

            return DecodeResult(True, ctx, None)

        except Exception as ex:
            logger.exception("Error decoding telemetry buffer")
            return DecodeResult(False, {}, f"Exception: {ex}")
    
    def decode_packet_with_schema_id(self, buf: bytes) -> DecodeResult:
        """
        Decode buffer with schema_id in first byte.
        Uses cached codecs for maximum performance.
        
        Args:
            buf: Raw packet bytes with schema_id in first byte
        
        Returns:
            DecodeResult with decoded data or error
        """
        if len(buf) < 1:
            return DecodeResult(False, {}, "Buffer too short to read schema_id")
        
        schema_id = read_uint(buf, "0-7", 8)
        schema = SCHEMA_ROUTES.get(schema_id)
        
        if not schema:
            return DecodeResult(False, {}, f"Unknown schema_id: {schema_id}")
        
        with self._cache_lock:
            if schema_id not in self._codec_cache:
                self._codec_cache[schema_id] = TelemetryCodec(schema["source_schema_path"])
            codec = self._codec_cache[schema_id]
        
        result = codec.decode_packet(buf)
        
        if result.ok:
            result.data["_schema_id"] = schema_id
        
        return result

    def decode_packets_batch(self, buffers: List[bytes]) -> List[DecodeResult]:
        """
        Decode multiple packets in batch (single-threaded).
        
        Args:
            buffers: List of raw packet bytes
        
        Returns:
            List of DecodeResult objects
        """
        results = []
        for buf in buffers:
            results.append(self.decode_packet_with_schema_id(buf))
        return results

    @staticmethod
    def decode_packets_parallel(
        buffers: List[bytes],
        num_workers: Optional[int] = None,
        chunk_size: Optional[int] = None
    ) -> List[DecodeResult]:
        """
        Decode multiple packets in parallel using multiprocessing.
        
        Args:
            buffers: List of raw packet bytes
            num_workers: Number of worker processes (default: min(cpu_count(), 4))
            chunk_size: Chunk size for processing (default: auto)
        
        Returns:
            List of DecodeResult objects
        """
        if not buffers:
            return []
        
        if num_workers is None:
            num_workers = min(cpu_count(), 4)
        
        if chunk_size is None:
            chunk_size = max(10, len(buffers) // (num_workers * 2))
        
        logger.debug(f"Multiprocessing decode: {len(buffers)} packets, {num_workers} workers, chunk_size={chunk_size}")
        
        with Pool(processes=num_workers) as pool:
            results = pool.map(_decode_single_packet, buffers, chunksize=chunk_size)
        
        return results

    @staticmethod
    def smart_decode(buffers: List[bytes], threshold: int = 100) -> List[DecodeResult]:
        """
        Automatically choose between single-threaded and multiprocessing.
        
        Args:
            buffers: List of raw packet bytes
            threshold: Packet count threshold for using multiprocessing
        
        Returns:
            List of DecodeResult objects
        """
        if len(buffers) < threshold:
            # Single-threaded for small batches
            schema_path = None
            if buffers:
                try:
                    schema_id = read_uint(buffers[0], "0-7", 8)
                    route = SCHEMA_ROUTES.get(schema_id)
                    if route:
                        schema_path = route["source_schema_path"]
                except:
                    pass
            
            codec = TelemetryCodec(schema_path=schema_path)
            return codec.decode_packets_batch(buffers)
        else:
            # Multiprocessing for large batches
            return TelemetryCodec.decode_packets_parallel(buffers)

    def encode_packet(self, fields: Dict[str, Any]) -> bytes:
        """
        Encode fields to bytearray according to schema.
        
        Args:
            fields: Dictionary of field values
        
        Returns:
            Encoded packet bytes
        """
        b = bytearray(self._total_bytes)

        extra_fields = set(fields) - self._allowed_fields
        if extra_fields:
            raise ValueError(f"Unknown fields in input: {extra_fields}")

        missing_fields = self._allowed_fields - set(fields)
        if missing_fields:
            raise ValueError(f"Missing required fields: {missing_fields}")

        for name, spec in self._sorted_fields:
            write_generic(b, name, spec, fields[name])

        if self._validation_crc:
            s, e = parse_pos(self._validation_crc["range_bits"])
            crc = crc32c(bytes(b[: (e // 8) + 1]))
            field = self._validation_crc["field"]
            fs = self.schema[field]
            s2, e2 = parse_pos(fs["pos"])
            set_bits_le(b, s2, e2, crc)

        return bytes(b)
