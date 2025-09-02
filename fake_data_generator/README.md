# Advanced Telemetry Generator

High-performance telemetry data generator with binary schema support, CRC32C checksums, and fault injection capabilities for realistic testing scenarios.

## Features

- **Binary Schema Support**: Efficient fixed-width binary record generation
- **CRC32C Checksums**: Built-in data integrity verification
- **Fault Injection**: Simulate real-world data corruption and errors
- **Multiple Output Formats**: Binary, JSON, NDJSON, InfluxDB Line Protocol
- **GPU Acceleration**: Optional CUDA acceleration for high-throughput generation
- **Load Profiles**: Predefined performance testing scenarios
- **Rolling Files**: Automatic file rotation based on size limits

## Quick Start

### Installation

```bash
# Install the package
pip install -e .

# Optional: Install for better CRC32C performance
pip install google-crc32c

# Verify installation
telegen --help
```

### Basic Usage

```bash
# Generate basic telemetry data
telegen generate --schema gpu_telemetry_schema.json --duration 60

# Generate with CRC verification
telegen generate --schema gpu_telemetry_schema.json --verify-crc --duration 60

# Generate with fault injection
telegen generate --schema gpu_telemetry_schema.json --fault-profile testing --duration 60
```

## Schema Format

The system uses a binary schema format with the following structure:

```json
{
  "schema_name": "gpu_telemetry_flat_v1",
  "endianness": "little",
  "total_bits": 384,
  "validation": {
    "crc32c": {
      "field": "crc32c",
      "range_bits": "0-351"
    }
  },
  "fields": [
    {
      "name": "timestamp_ns",
      "type": "np.uint64",
      "bits": 64,
      "start_bit": 0,
      "end_bit": 63
    }
  ]
}
```

## Commands

### Generate Data

```bash
telegen generate [OPTIONS]
```

**Essential Options:**
- `--schema, -s`: Path to binary JSON schema file (required)
- `--duration, -d`: Generation duration in seconds (default: 60)
- `--rate, -r`: Records per second (default: 1000)
- `--format, -f`: Output format: binary, json, ndjson, influx
- `--out-dir, -o`: Output directory (default: data/)

**Performance Options:**
- `--load-profile, -l`: Use predefined profile (low, medium, high, stress)
- `--batch-size, -b`: Batch size for writing (default: 100)
- `--workers, -w`: Number of worker threads (default: 4)
- `--gpu`: Enable GPU acceleration
- `--compress`: Enable gzip compression

**CRC32C Options:**
- `--verify-crc`: Enable CRC verification during generation
- `--crc-sample-rate`: Fraction of records to verify (default: 0.01)

**Fault Injection Options:**
- `--enable-faults`: Enable fault injection
- `--fault-profile`: Predefined profile (development, testing, stress)
- `--fault-rate`: Global fault injection rate (0.0-1.0)
- `--fault-types`: Specific fault types to include
- `--save-fault-report`: Save detailed fault report

### Validate Schema

```bash
telegen validate --schema gpu_telemetry_schema.json [OPTIONS]
```

**Options:**
- `--records, -n`: Number of test records (default: 1000)
- `--show-sample`: Display sample record data
- `--check-size`: Verify record size consistency
- `--test-faults`: Test fault injection functionality
- `--test-crc`: Test CRC32C checksum functionality

### Test CRC32C

```bash
telegen test-crc32c
```

Tests CRC32C implementation with known test vectors and performance benchmarks.

### List Load Profiles

```bash
telegen profiles
```

Shows available load profiles with resource estimates.

### Schema Information

```bash
telegen info gpu_telemetry_schema.json
```

Displays detailed schema information including field layout and CRC configuration.

## Load Profiles

| Profile | Rate (rec/s) | Use Case |
|---------|-------------|----------|
| `low` | 100 | Development testing |
| `medium` | 1,000 | Integration testing |
| `high` | 10,000 | Performance testing |
| `stress` | 50,000 | Maximum load testing |
| `burst` | Variable | Burst pattern testing |
| `realistic` | Variable | Real-world simulation |

## Fault Injection

### Fault Types

- `out_of_range`: Values outside expected ranges
- `wrong_type`: Incorrect data types
- `missing_field`: Required fields missing
- `null_values`: Null or zero values
- `enum_invalid`: Invalid enumeration values
- `string_corruption`: Corrupted strings
- `timestamp_drift`: Incorrect timestamps
- `sequence_break`: Broken sequence numbering

### Fault Profiles

```bash
# Light faults for development (2% rate)
telegen generate --schema schema.json --fault-profile development

# Diverse faults for testing (5% rate)
telegen generate --schema schema.json --fault-profile testing

# Heavy faults for stress testing (15% rate)
telegen generate --schema schema.json --fault-profile stress
```

### Custom Fault Configuration

```bash
# Create custom fault config
telegen create-fault-config my_faults.json --profile testing

# Use custom config
telegen generate --schema schema.json --fault-config my_faults.json
```

## CRC32C Verification

The system supports CRC32C checksums for data integrity:

### Features
- Automatic CRC calculation during record packing
- Optional verification during generation
- Fast native implementation with Python fallback
- Configurable sampling rate for performance

### Usage
```bash
# Generate with CRC verification (1% sampling)
telegen generate --schema schema.json --verify-crc

# Custom sampling rate (5%)
telegen generate --schema schema.json --verify-crc --crc-sample-rate 0.05

# Test CRC implementation
telegen test-crc32c
```

## Examples

### Development Testing
```bash
# Quick validation
telegen validate --schema gpu_telemetry_schema.json --test-crc --records 1000

# Short generation run
telegen generate --schema gpu_telemetry_schema.json --load-profile low --duration 30
# with faults
telegen generate --schema gpu_telemetry_schema.json --types types.json --rate 100 --duration 5 --format json --enable-faults --fault-types out_of_range,wrong_type,missing_field --fault-rate 0.2 --verify-crc --crc-sample-rate 0.1
```


### Integration Testing
```bash
# Medium load with fault injection
telegen generate --schema gpu_telemetry_schema.json \
  --load-profile medium \
  --fault-profile testing \
  --verify-crc \
  --duration 300
```

### Performance Testing
```bash
# High-performance generation
telegen generate --schema gpu_telemetry_schema.json \
  --load-profile high \
  --gpu \
  --workers 8 \
  --duration 600 \
  --rotate-size 1GB
```

### Stress Testing
```bash
# Maximum load with extensive faults
telegen generate --schema gpu_telemetry_schema.json \
  --rate 100000 \
  --fault-profile stress \
  --workers 16 \
  --duration 1800 \
  --compress
```

## Output Files

Generated files follow the pattern: `{prefix}_{timestamp}_{sequence}.{ext}`

- **Binary format**: `.bin` files with fixed 48-byte records
- **JSON format**: `.json` files with formatted arrays
- **NDJSON format**: `.ndjson` files with one record per line
- **InfluxDB format**: `.txt` files in line protocol format

## Performance

### Typical Performance
- **Single-threaded**: 1,000-10,000 records/second
- **Multi-threaded**: 10,000-100,000 records/second
- **GPU-accelerated**: 50,000+ records/second
- **Record size**: 48 bytes (fixed)

### Memory Usage
- **Base usage**: ~50-100 MB
- **Per worker thread**: ~10-20 MB
- **GPU acceleration**: +100-500 MB
- **Batch processing**: Scales with batch size

## Troubleshooting

### Common Issues

**Schema validation errors:**
```bash
telegen info gpu_telemetry_schema.json  # Check schema details
telegen validate --schema gpu_telemetry_schema.json  # Test schema
```

**CRC32C not working:**
```bash
telegen test-crc32c  # Test CRC implementation
pip install google-crc32c  # Install native implementation
```

**Performance issues:**
- Increase `--batch-size` for better throughput
- Use `--workers` for multi-threading
- Enable `--gpu` for acceleration
- Use `--compress` to reduce disk usage

**Memory issues:**
- Reduce `--batch-size`
- Use smaller `--rotate-size`
- Avoid too many worker threads

### Debug Mode
```bash
# Verbose output for debugging
telegen generate --schema schema.json --verbose --duration 10

# Quiet mode for automation
telegen generate --schema schema.json --quiet --duration 60
```

## Requirements

- Python 3.8+
- NumPy (for data types)
- Click (for CLI)
- Optional: google-crc32c (for performance)
- Optional: CUDA (for GPU acceleration)

## License

[Your license information here]

## Support

For issues and questions:
1. Check the troubleshooting section
2. Run validation commands to verify setup
3. Use verbose mode for detailed error information