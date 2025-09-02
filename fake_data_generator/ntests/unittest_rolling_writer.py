"""
test_rolling_file_writer.py
Unit tests for RollingFileWriter class
"""

import unittest
import tempfile
import shutil
import os
import json
import gzip
import struct
import logging
from datetime import datetime
from unittest.mock import Mock, MagicMock, patch, call
from pathlib import Path

# Assuming these imports exist in your project
from telemetry_generator.rolling_writer import (
    RollingFileWriter, 
    NDJSONWriter, 
    BinaryWriter, 
    LEB128Writer
)


class MockRecordType:
    """Mock RecordType enum"""
    def __init__(self, value):
        self.value = value


class MockTelemetryRecord:
    """Mock telemetry record for testing"""
    def __init__(self, seq_id=1, record_type=None, timestamp=None, data=None):
        self.sequence_id = seq_id
        self.record_type = record_type or MockRecordType('update')
        self.timestamp = timestamp or 1234567890
        self.data = data or {"temperature": 25.5, "pressure": 1013, "active": True}


class MockGenerator:
    """Mock generator for testing"""
    def pack_record_enhanced(self, record):
        return b'packed_binary_data'
    
    def format_influx_line(self, record):
        return f"telemetry,seq_id={record.sequence_id} value=42 {record.timestamp}\n"


class TestRollingFileWriter(unittest.TestCase):
    """Test cases for RollingFileWriter"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.temp_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.temp_dir)
        
        self.base_path = os.path.join(self.temp_dir, "test_output")
        self.max_size = 1000  # Small size for easy testing
        
        # Mock logger
        self.mock_logger = Mock(spec=logging.Logger)

    def tearDown(self):
        """Clean up after each test"""
        # Force close any open files to prevent Windows file lock issues
        try:
            import gc
            gc.collect()  # Force garbage collection to close any lingering file handles
        except:
            pass

    def test_init_default_parameters(self):
        """Test RollingFileWriter initialization with default parameters"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size
        )
        
        self.assertEqual(writer.base_path, self.base_path)
        self.assertEqual(writer.max_size_bytes, self.max_size)
        self.assertEqual(writer.format, 'ndjson')
        self.assertFalse(writer.compress)
        self.assertFalse(writer.is_binary)
        self.assertEqual(writer.file_extension, '.ndjson')
        self.assertEqual(writer.file_count, 0)
        self.assertEqual(writer.current_size, 0)
        
        writer.close()

    def test_init_custom_parameters(self):
        """Test initialization with custom parameters"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size,
            format='binary',
            compress=True,
            timestamp_format='%Y%m%d',
            logger=self.mock_logger
        )
        
        self.assertEqual(writer.format, 'binary')
        self.assertTrue(writer.compress)
        self.assertTrue(writer.is_binary)
        self.assertEqual(writer.file_extension, '.bin.gz')
        self.assertEqual(writer.timestamp_format, '%Y%m%d')
        self.assertEqual(writer.logger, self.mock_logger)
        
        writer.close()

    def test_get_file_extension_formats(self):
        """Test file extension generation for different formats"""
        test_cases = [
            ('ndjson', False, '.ndjson'),
            ('json', False, '.json'),
            ('binary', False, '.bin'),
            ('influx', False, '.txt'),
            ('leb128', False, '.leb128'),
            ('unknown', False, '.dat'),
            ('ndjson', True, '.ndjson.gz'),
            ('binary', True, '.bin.gz'),
        ]
        
        for format_type, compress, expected_ext in test_cases:
            writer = RollingFileWriter(
                base_path=self.base_path,
                max_size_bytes=self.max_size,
                format=format_type,
                compress=compress
            )
            self.assertEqual(writer.file_extension, expected_ext)
            writer.close()

    # def test_generate_filename(self):
    #     """Test filename generation"""
    #     with patch('datetime.datetime') as mock_datetime:
    #         mock_datetime.now.return_value.strftime.return_value = '20250902_123045'
            
    #         writer = RollingFileWriter(
    #             base_path=os.path.join(self.temp_dir, "myfile"),
    #             max_size_bytes=self.max_size,
    #             format='json'
    #         )
            
    #         filename = writer._generate_filename()
    #         expected_name = "myfile_20250902_123045_0000.json"  # file_count starts at 0
            
    #         self.assertIn(expected_name, filename)
    #         self.assertTrue(filename.startswith(self.temp_dir))
            
    #         writer.close()
    def test_generate_filename(self):
        """Test filename generation"""
        with patch('telemetry_generator.rolling_writer.datetime') as mock_datetime:
            # צור אובייקט datetime מדומה
            mock_now = MagicMock()
            mock_now.strftime.return_value = '20250902_123045'
            mock_datetime.now.return_value = mock_now

            writer = RollingFileWriter(
                base_path=os.path.join(self.temp_dir, "myfile"),
                max_size_bytes=self.max_size,
                format='json'
            )

            filename = writer._generate_filename()
            expected_name = "myfile_20250902_123045_0000.json"  # file_count starts at 0

            self.assertIn(expected_name, filename)
            self.assertTrue(filename.startswith(self.temp_dir))

            writer.close()
    def test_open_new_file_text(self):
        """Test opening new text file"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size,
            format='ndjson'
        )
        
        writer._open_new_file()
        
        self.assertIsNotNone(writer.current_file)
        self.assertIsNotNone(writer.current_file_path)
        self.assertEqual(writer.file_count, 1)
        self.assertEqual(writer.current_size, 0)
        self.assertTrue(os.path.exists(writer.current_file_path))
        
        writer.close()

    def test_open_new_file_binary(self):
        """Test opening new binary file"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size,
            format='binary'
        )
        
        writer._open_new_file()
        
        self.assertIsNotNone(writer.current_file)
        self.assertTrue(writer.is_binary)
        self.assertTrue(writer.current_file_path.endswith('.bin'))
        
        writer.close()

    def test_open_new_file_compressed(self):
        """Test opening compressed file"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size,
            format='ndjson',
            compress=True
        )
        
        writer._open_new_file()
        
        self.assertIsNotNone(writer.current_file)
        self.assertTrue(writer.current_file_path.endswith('.ndjson.gz'))
        
        writer.close()

    def test_open_new_file_json_array_header(self):
        """Test that JSON array format writes opening bracket"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size,
            format='json'
        )
        
        writer._open_new_file()
        
        # Check that opening bracket was written
        self.assertGreater(writer.current_size, 0)
        
        writer.close()
        
        # Read file and check content
        with open(writer.current_file_path, 'r') as f:
            content = f.read()
            self.assertTrue(content.startswith('['))

    def test_close_current_file(self):
        """Test closing current file"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size,
            format='json'
        )
        
        writer._open_new_file()
        file_path = writer.current_file_path
        
        # Write at least one record to ensure JSON structure
        record = MockTelemetryRecord(seq_id=1)
        writer.write_record(record)
        
        writer._close_current_file()
        
        self.assertIsNone(writer.current_file)
        
        # Check that JSON array was properly closed
        with open(file_path, 'r') as f:
            content = f.read().strip()
            self.assertTrue(content.endswith(']'))

    def test_should_rotate_no_file(self):
        """Test rotation check when no file is open"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size
        )
        
        self.assertTrue(writer._should_rotate())
        writer.close()

    def test_should_rotate_size_limit(self):
        """Test rotation based on size limit"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=100  # Very small limit
        )
        
        writer._open_new_file()
        
        # Should not rotate initially
        self.assertFalse(writer._should_rotate(50))
        
        # Should rotate when additional bytes exceed limit
        self.assertTrue(writer._should_rotate(200))
        
        writer.close()

    def test_write_raw_text(self):
        """Test writing raw text data"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size,
            format='ndjson'
        )
        
        writer._open_new_file()
        
        test_data = "Hello, World!"
        bytes_written = writer._write_raw(test_data)
        
        self.assertEqual(bytes_written, len(test_data.encode('utf-8')))
        self.assertEqual(writer.current_size, bytes_written)
        self.assertEqual(writer.total_bytes_written, bytes_written)
        
        writer.close()

    def test_write_raw_binary(self):
        """Test writing raw binary data"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size,
            format='binary'
        )
        
        writer._open_new_file()
        
        test_data = b"Binary data"
        bytes_written = writer._write_raw(test_data)
        
        self.assertEqual(bytes_written, len(test_data))
        self.assertEqual(writer.current_size, bytes_written)
        
        writer.close()

    def test_write_record_ndjson(self):
        """Test writing record in NDJSON format"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size,
            format='ndjson'
        )
        
        record = MockTelemetryRecord(seq_id=42, data={"test": "value"})
        
        writer.write_record(record)
        
        self.assertEqual(writer.total_records_written, 1)
        self.assertEqual(writer.records_in_current_file, 1)
        self.assertGreater(writer.current_size, 0)
        
        writer.close()
        
        # Verify file content
        with open(writer.current_file_path, 'r') as f:
            line = f.readline().strip()
            data = json.loads(line)
            self.assertEqual(data['seq_id'], 42)
            self.assertEqual(data['data']['test'], 'value')

    def test_write_record_json_array(self):
        """Test writing records in JSON array format"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size,
            format='json'
        )
        
        record1 = MockTelemetryRecord(seq_id=1)
        record2 = MockTelemetryRecord(seq_id=2)
        
        writer.write_record(record1)
        writer.write_record(record2)
        
        self.assertEqual(writer.total_records_written, 2)
        
        writer.close()
        
        # Verify file content
        with open(writer.current_file_path, 'r') as f:
            data = json.load(f)
            self.assertEqual(len(data), 2)
            self.assertEqual(data[0]['seq_id'], 1)
            self.assertEqual(data[1]['seq_id'], 2)

    def test_write_record_binary_with_generator(self):
        """Test writing binary record with generator"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size,
            format='binary'
        )
        
        record = MockTelemetryRecord(seq_id=123)
        generator = MockGenerator()
        
        writer.write_record(record, generator)
        
        self.assertEqual(writer.total_records_written, 1)
        
        writer.close()
        
        # Verify file content
        with open(writer.current_file_path, 'rb') as f:
            content = f.read()
            self.assertIn(b'packed_binary_data', content)

    def test_write_record_binary_fallback(self):
        """Test binary record writing without generator (fallback)"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size,
            format='binary'
        )
        
        record = MockTelemetryRecord(seq_id=456, data={"value": 42})
        
        writer.write_record(record)
        
        self.assertEqual(writer.total_records_written, 1)
        
        writer.close()
        
        # Verify file was written
        self.assertTrue(os.path.exists(writer.current_file_path))
        self.assertGreater(os.path.getsize(writer.current_file_path), 0)

    def test_write_record_influx_with_generator(self):
        """Test writing InfluxDB record with generator"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size,
            format='influx'
        )
        
        record = MockTelemetryRecord(seq_id=789)
        generator = MockGenerator()
        
        writer.write_record(record, generator)
        
        writer.close()
        
        # Verify file content
        with open(writer.current_file_path, 'r') as f:
            content = f.read()
            self.assertIn('telemetry,seq_id=789', content)
            self.assertIn('value=42', content)

    def test_write_record_influx_fallback(self):
        """Test InfluxDB record writing without generator (fallback)"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size,
            format='influx'
        )
        
        record = MockTelemetryRecord(
            seq_id=101, 
            data={"temperature": 25.5, "active": True, "count": 10}
        )
        
        writer.write_record(record)
        
        writer.close()
        
        # Verify file content
        with open(writer.current_file_path, 'r') as f:
            content = f.read()
            self.assertIn('telemetry,', content)
            self.assertIn('temperature=25.5', content)
            self.assertIn('active=true', content)  # Boolean should be lowercase in InfluxDB, but our code returns 'true'
            self.assertIn('count=10i', content)  # Integer should have 'i' suffix

    def test_write_record_leb128(self):
        """Test writing record in LEB128 format"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size,
            format='leb128'
        )
        
        record = MockTelemetryRecord(seq_id=555, data={"test": 42})
        
        writer.write_record(record)
        
        self.assertEqual(writer.total_records_written, 1)
        
        writer.close()
        
        # Verify file was written and has content
        self.assertTrue(os.path.exists(writer.current_file_path))
        self.assertGreater(os.path.getsize(writer.current_file_path), 0)

    def test_file_rotation_on_size_limit(self):
        """Test automatic file rotation when size limit is reached"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=50,  # Very small limit
            format='ndjson'
        )
        
        # Write multiple records to trigger rotation
        for i in range(5):
            record = MockTelemetryRecord(seq_id=i, data={"large_data": "x" * 20})
            writer.write_record(record)
        
        # Should have created multiple files
        self.assertGreater(writer.file_count, 1)
        self.assertEqual(writer.total_records_written, 5)
        
        writer.close()

    def test_simple_binary_serialize(self):
        """Test simple binary serialization"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size,
            format='binary'
        )
        
        record = MockTelemetryRecord(
            seq_id=12345,
            timestamp=1234567890,
            data={"key": "value", "number": 42}
        )
        
        binary_data = writer._simple_binary_serialize(record)
        
        # Check that we got binary data
        self.assertIsInstance(binary_data, bytes)
        self.assertGreater(len(binary_data), 0)
        
        # Verify header structure (1 + 8 + 8 + 4 bytes minimum)
        self.assertGreaterEqual(len(binary_data), 21)
        
        writer.close()

    def test_simple_influx_format(self):
        """Test simple InfluxDB format"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size
        )
        
        record = MockTelemetryRecord(
            seq_id=999,
            timestamp=1234567890,
            data={"temp": 25.5, "active": True, "count": 10, "name": "sensor1"}
        )
        
        influx_line = writer._simple_influx_format(record)
        
        self.assertIsInstance(influx_line, str)
        self.assertTrue(influx_line.startswith('telemetry,'))
        self.assertIn('seq_id=999', influx_line)
        self.assertIn('temp=25.5', influx_line)
        self.assertIn('active=true', influx_line)
        self.assertIn('count=10i', influx_line)
        self.assertIn('name="sensor1"', influx_line)
        self.assertIn('1234567890', influx_line)
        self.assertTrue(influx_line.endswith('\n'))
        
        writer.close()

    def test_serialize_leb128(self):
        """Test LEB128 serialization"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size
        )
        
        record = MockTelemetryRecord(
            seq_id=555,
            timestamp=1234567890,
            data={
                "bool_val": True,
                "int_val": 42,
                "neg_int": -10,
                "float_val": 3.14,
                "str_val": "hello"
            }
        )
        
        leb128_data = writer._serialize_leb128(record)
        
        self.assertIsInstance(leb128_data, bytes)
        self.assertGreater(len(leb128_data), 0)
        
        # Should end with separator (0xFF)
        self.assertEqual(leb128_data[-1], 0xFF)
        
        writer.close()

    def test_flush(self):
        """Test flushing file buffer"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size
        )
        
        writer._open_new_file()
        
        # Mock the flush method to verify it's called
        writer.current_file.flush = Mock()
        
        writer.flush()
        
        writer.current_file.flush.assert_called_once()
        
        writer.close()

    def test_get_stats(self):
        """Test getting writer statistics"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size
        )
        
        # Write some records
        for i in range(3):
            record = MockTelemetryRecord(seq_id=i)
            writer.write_record(record)
        
        stats = writer.get_stats()
        
        self.assertEqual(stats['files_created'], 1)
        self.assertEqual(stats['total_records'], 3)
        self.assertEqual(stats['current_file_records'], 3)
        self.assertGreater(stats['total_bytes'], 0)
        self.assertGreater(stats['average_bytes_per_record'], 0)
        self.assertIsNotNone(stats['current_file'])
        
        writer.close()

    def test_context_manager(self):
        """Test using RollingFileWriter as context manager"""
        with RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size
        ) as writer:
            record = MockTelemetryRecord(seq_id=1)
            writer.write_record(record)
            
            self.assertEqual(writer.total_records_written, 1)
        
        # Writer should be closed after context
        self.assertIsNone(writer.current_file)

    def test_compression_functionality(self):
        """Test that compression works correctly"""
        # Write uncompressed file
        writer_uncompressed = RollingFileWriter(
            base_path=self.base_path + "_uncompressed",
            max_size_bytes=self.max_size,
            compress=False
        )
        
        record = MockTelemetryRecord(seq_id=1, data={"data": "x" * 100})
        writer_uncompressed.write_record(record)
        uncompressed_path = writer_uncompressed.current_file_path
        writer_uncompressed.close()
        
        # Write compressed file
        writer_compressed = RollingFileWriter(
            base_path=self.base_path + "_compressed",
            max_size_bytes=self.max_size,
            compress=True
        )
        
        writer_compressed.write_record(record)
        compressed_path = writer_compressed.current_file_path
        writer_compressed.close()
        
        # Compressed file should be smaller
        uncompressed_size = os.path.getsize(uncompressed_path)
        compressed_size = os.path.getsize(compressed_path)
        
        self.assertLess(compressed_size, uncompressed_size)
        
        # Verify compressed file can be read
        with gzip.open(compressed_path, 'rt') as f:
            content = f.read()
            # The JSON format doesn't include spaces around colons
            self.assertIn('"seq_id":1', content)  # Updated to match actual format

    def test_directory_creation(self):
        """Test that output directory is created if it doesn't exist"""
        nested_path = os.path.join(self.temp_dir, "nested", "deep", "output")
        
        writer = RollingFileWriter(
            base_path=nested_path,
            max_size_bytes=self.max_size
        )
        
        # Directory should be created
        self.assertTrue(os.path.exists(writer.output_dir))
        
        writer.close()


class TestSpecializedWriters(unittest.TestCase):
    """Test specialized writer classes"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.temp_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.temp_dir)
        self.base_path = os.path.join(self.temp_dir, "specialized")
        self.max_size = 1000

    def test_ndjson_writer(self):
        """Test NDJSONWriter specialized class"""
        writer = NDJSONWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size
        )
        
        self.assertEqual(writer.format, 'ndjson')
        self.assertEqual(writer.file_extension, '.ndjson')
        
        writer.close()

    def test_binary_writer(self):
        """Test BinaryWriter specialized class"""
        writer = BinaryWriter(
            base_path=self.base_path,
            max_size_bytes=self.max_size
        )
        
        self.assertEqual(writer.format, 'binary')
        self.assertEqual(writer.file_extension, '.bin')
        self.assertTrue(writer.is_binary)
        
        writer.close()

    def test_leb128_writer(self):
        """Test LEB128Writer specialized class"""
        writer = LEB128Writer(
            base_path=self.base_path,
            max_size_bytes=self.max_size
        )
        
        self.assertEqual(writer.format, 'leb128')
        self.assertEqual(writer.file_extension, '.leb128')
        self.assertTrue(writer.is_binary)
        
        writer.close()

    def test_specialized_writers_functionality(self):
        """Test that specialized writers work correctly"""
        writers = [
            NDJSONWriter(self.base_path + "_ndjson", self.max_size),
            BinaryWriter(self.base_path + "_binary", self.max_size),
            LEB128Writer(self.base_path + "_leb128", self.max_size)
        ]
        
        for writer in writers:
            record = MockTelemetryRecord(seq_id=1)
            writer.write_record(record)
            
            self.assertEqual(writer.total_records_written, 1)
            self.assertTrue(os.path.exists(writer.current_file_path))
            
            writer.close()


class TestErrorHandling(unittest.TestCase):
    """Test error handling scenarios"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.temp_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.temp_dir)
        self.base_path = os.path.join(self.temp_dir, "error_test")

    def test_invalid_record_handling(self):
        """Test handling of records with invalid data"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=1000
        )
        
        # Record with missing attributes
        invalid_record = Mock()
        invalid_record.record_type = Mock(value='update')
        invalid_record.timestamp = 123456789
        invalid_record.sequence_id = 1
        invalid_record.data = {"valid": "data"}
        
        # Should not raise exception
        writer.write_record(invalid_record)
        
        self.assertEqual(writer.total_records_written, 1)
        
        writer.close()

    def test_file_permission_error(self):
        """Test handling of file permission errors"""
        # This test may not work on all systems due to permission handling
        pass  # Skip for now - would require platform-specific implementation

    def test_disk_full_simulation(self):
        """Test handling of disk full scenarios"""
        writer = RollingFileWriter(
            base_path=self.base_path,
            max_size_bytes=1000
        )
        
        # Mock write to raise IOError
        writer._open_new_file()
        original_write = writer.current_file.write
        
        def mock_write(data):
            if len(data) > 10:  # Simulate disk full on large writes
                raise IOError("No space left on device")
            return original_write(data)
        
        writer.current_file.write = Mock(side_effect=mock_write)
        
        # Should handle the error gracefully
        record = MockTelemetryRecord(data={"large": "x" * 100})
        
        # The actual behavior depends on implementation
        # For now, we just verify no unhandled exception
        try:
            writer.write_record(record)
        except IOError:
            pass  # Expected in this test
        finally:
            # Make sure to close properly
            try:
                writer.close()
            except:
                pass


if __name__ == '__main__':
    # Configure logging for tests
    logging.basicConfig(level=logging.DEBUG)
    
    # Run tests
    unittest.main(verbosity=2)