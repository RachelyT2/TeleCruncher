"""
test_file_writer.py
Unit tests for TelemetryFileWriter class
"""

import unittest
import tempfile
import shutil
import os
import json
import logging
import asyncio
from unittest.mock import Mock, MagicMock, patch, call
from typing import Dict, List
from concurrent.futures import ThreadPoolExecutor

# Assuming these imports exist in your project
from telemetry_generator.file_writer import TelemetryFileWriter
from telemetry_generator.types_and_enums import RecordType, OutputFormat, TelemetryRecord
from telemetry_generator.formatters import OutputFormatter


class MockTelemetryRecord:
    """Mock telemetry record for testing"""
    def __init__(self, seq_id=1, record_type=RecordType.UPDATE):
        self.seq_id = seq_id
        self.record_type = record_type
        self.timestamp = 1234567890
        self.data = {"value": 42}


class MockGenerator:
    """Mock generator for testing"""
    def __init__(self, output_dir=".", default_record_type=RecordType.UPDATE):
        self.output_dir = output_dir
        self.default_record_type = default_record_type
        self._next_seq_id = 1
        self.formatter = Mock()
        
    def generate_enhanced_record(self, record_type=RecordType.UPDATE):
        record = MockTelemetryRecord(self._next_seq_id, record_type)
        self._next_seq_id += 1
        return record
    
    def pack_record_enhanced(self, record):
        return b'binary_data'
    
    def format_ndjson(self, record):
        return f'{{"seq_id": {record.seq_id}, "type": "{record.record_type.name}"}}\n'
    
    def format_influx_line(self, record, measurement_name):
        return f'{measurement_name},type={record.record_type.name} value={record.data["value"]} {record.timestamp}\n'


class TestTelemetryFileWriter(unittest.TestCase):
    """Test cases for TelemetryFileWriter"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.temp_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.temp_dir)
        
        # Mock logger
        self.mock_logger = Mock(spec=logging.Logger)
        
        # Mock generator class and schema
        self.mock_generator_class = Mock(return_value=MockGenerator())
        self.mock_schema = {"test": "schema"}
        
        # Create file writer instance
        self.file_writer = TelemetryFileWriter(
            generator_class=self.mock_generator_class,
            schema=self.mock_schema,
            logger=self.mock_logger
        )
        
        # Create mock generator
        self.mock_generator = MockGenerator(output_dir=self.temp_dir)

    def test_init(self):
        """Test TelemetryFileWriter initialization"""
        writer = TelemetryFileWriter(
            generator_class=self.mock_generator_class,
            schema=self.mock_schema,
            logger=self.mock_logger,
            types_file="test_types.py"
        )
        
        self.assertEqual(writer.generator_class, self.mock_generator_class)
        self.assertEqual(writer.schema, self.mock_schema)
        self.assertEqual(writer.logger, self.mock_logger)
        self.assertEqual(writer.types_file, "test_types.py")

    def test_init_without_logger(self):
        """Test initialization without providing logger"""
        writer = TelemetryFileWriter(
            generator_class=self.mock_generator_class,
            schema=self.mock_schema
        )
        
        self.assertIsNotNone(writer.logger)
        # Check that logger name contains the module name
        self.assertIn('file_writer', writer.logger.name)

    def test_write_records_enhanced_binary(self):
        """Test writing records in binary format"""
        file_path = os.path.join(self.temp_dir, "test_binary.bin")
        
        self.file_writer.write_records_enhanced(
            generator=self.mock_generator,
            path=file_path,
            num_records=5,
            output_format=OutputFormat.BINARY
        )
        
        # Check file exists and has content
        self.assertTrue(os.path.exists(file_path))
        with open(file_path, 'rb') as f:
            content = f.read()
            self.assertEqual(len(content), 5 * len(b'binary_data'))

    def test_write_records_enhanced_json(self):
        """Test writing records in JSON format"""
        file_path = os.path.join(self.temp_dir, "test_json.json")
        
        # Mock the formatter's prepare_json_array_data method
        self.mock_generator.formatter.prepare_json_array_data = Mock(
            side_effect=lambda record: {
                "seq_id": record.seq_id,
                "type": record.record_type.name,
                "timestamp": record.timestamp,
                "data": record.data
            }
        )
        
        self.file_writer.write_records_enhanced(
            generator=self.mock_generator,
            path=file_path,
            num_records=3,
            output_format=OutputFormat.JSON
        )
        
        # Check file exists and contains valid JSON
        self.assertTrue(os.path.exists(file_path))
        with open(file_path, 'r') as f:
            data = json.load(f)
            self.assertEqual(len(data), 3)
            self.assertEqual(data[0]["seq_id"], 1)

    def test_write_records_enhanced_ndjson(self):
        """Test writing records in NDJSON format"""
        file_path = os.path.join(self.temp_dir, "test_ndjson.json")
        
        self.file_writer.write_records_enhanced(
            generator=self.mock_generator,
            path=file_path,
            num_records=3,
            output_format='ndjson'
        )
        
        # Check file exists and contains NDJSON format
        self.assertTrue(os.path.exists(file_path))
        with open(file_path, 'r') as f:
            lines = f.readlines()
            self.assertEqual(len(lines), 3)
            # Parse first line as JSON
            first_record = json.loads(lines[0])
            self.assertEqual(first_record["seq_id"], 1)

    def test_write_records_enhanced_influx_line(self):
        """Test writing records in InfluxDB line format"""
        file_path = os.path.join(self.temp_dir, "test_influx.txt")
        measurement_name = "test_measurement"
        
        self.file_writer.write_records_enhanced(
            generator=self.mock_generator,
            path=file_path,
            num_records=2,
            output_format=OutputFormat.INFLUX_LINE,
            measurement_name=measurement_name
        )
        
        # Check file exists and contains InfluxDB line protocol
        self.assertTrue(os.path.exists(file_path))
        with open(file_path, 'r') as f:
            content = f.read()
            self.assertIn(measurement_name, content)
            self.assertIn("value=42", content)

    def test_write_records_enhanced_with_start_seq_id(self):
        """Test writing records with custom start sequence ID"""
        file_path = os.path.join(self.temp_dir, "test_seq.bin")
        start_seq = 100
        
        self.file_writer.write_records_enhanced(
            generator=self.mock_generator,
            path=file_path,
            num_records=1,
            output_format=OutputFormat.BINARY,
            start_seq_id=start_seq
        )
        
        # Verify sequence ID was set
        self.assertEqual(self.mock_generator._next_seq_id, start_seq + 1)

    def test_write_records_enhanced_with_record_type_ratio(self):
        """Test writing records with custom record type ratio"""
        file_path = os.path.join(self.temp_dir, "test_ratio.bin")
        record_type_ratio = {
            RecordType.UPDATE: 0.5,
            RecordType.EVENT: 0.5
        }
        
        with patch('random.random', side_effect=[0.3, 0.7]):
            self.file_writer.write_records_enhanced(
                generator=self.mock_generator,
                path=file_path,
                num_records=2,
                output_format=OutputFormat.BINARY,
                record_type_ratio=record_type_ratio
            )
        
        self.assertTrue(os.path.exists(file_path))

    def test_write_records_enhanced_with_progress_callback(self):
        """Test writing records with progress callback"""
        file_path = os.path.join(self.temp_dir, "test_progress.bin")
        progress_callback = Mock()
        
        self.file_writer.write_records_enhanced(
            generator=self.mock_generator,
            path=file_path,
            num_records=2000,
            output_format=OutputFormat.BINARY,
            progress_callback=progress_callback
        )
        
        # Check that progress callback was called
        progress_callback.assert_called()

    def test_write_records_enhanced_creates_directory(self):
        """Test that write_records_enhanced creates directory if it doesn't exist"""
        nested_path = os.path.join(self.temp_dir, "nested", "dir", "test.bin")
        
        self.file_writer.write_records_enhanced(
            generator=self.mock_generator,
            path=nested_path,
            num_records=1,
            output_format=OutputFormat.BINARY
        )
        
        self.assertTrue(os.path.exists(nested_path))

    def test_write_records_enhanced_error_handling(self):
        """Test error handling in write_records_enhanced"""
        # Test with read-only directory (mock os.makedirs to fail)
        file_path = os.path.join(self.temp_dir, "readonly", "test.bin")
        
        with patch('os.makedirs', side_effect=OSError("Permission denied")):
            with self.assertRaises(OSError):
                self.file_writer.write_records_enhanced(
                    generator=self.mock_generator,
                    path=file_path,
                    num_records=1,
                    output_format=OutputFormat.BINARY
                )

    def test_write_records_enhanced_io_error_handling(self):
        """Test IO error handling during file writing"""
        file_path = os.path.join(self.temp_dir, "io_error_test.bin")
        
        # Mock open to raise IOError
        with patch('builtins.open', side_effect=IOError("Disk full")):
            with self.assertRaises(IOError):
                self.file_writer.write_records_enhanced(
                    generator=self.mock_generator,
                    path=file_path,
                    num_records=1,
                    output_format=OutputFormat.BINARY
                )

    def test_generate_multiple_files_enhanced(self):
        """Test generating multiple files"""
        with patch.object(self.file_writer, '_write_enhanced_file_isolated') as mock_write:
            mock_write.return_value = None
            
            paths = self.file_writer.generate_multiple_files_enhanced(
                generator=self.mock_generator,
                num_files=3,
                records_per_file=100,
                file_prefix="test",
                output_format=OutputFormat.BINARY,
                max_workers=2
            )
            
            self.assertEqual(len(paths), 3)
            self.assertEqual(mock_write.call_count, 3)
            
            # Check that paths have correct format
            for i, path in enumerate(paths):
                expected_filename = f"test_{i:04d}.bin"
                self.assertIn(expected_filename, path)

    def test_generate_multiple_files_enhanced_json_extension(self):
        """Test that JSON files get correct extension"""
        with patch.object(self.file_writer, '_write_enhanced_file_isolated') as mock_write:
            mock_write.return_value = None
            
            paths = self.file_writer.generate_multiple_files_enhanced(
                generator=self.mock_generator,
                num_files=2,
                records_per_file=50,
                output_format=OutputFormat.JSON
            )
            
            for path in paths:
                self.assertTrue(path.endswith('.json'))

    def test_generate_multiple_files_enhanced_influx_extension(self):
        """Test that InfluxDB files get correct extension"""
        with patch.object(self.file_writer, '_write_enhanced_file_isolated') as mock_write:
            mock_write.return_value = None
            
            paths = self.file_writer.generate_multiple_files_enhanced(
                generator=self.mock_generator,
                num_files=2,
                records_per_file=50,
                output_format=OutputFormat.INFLUX_LINE
            )
            
            for path in paths:
                self.assertTrue(path.endswith('.txt'))

    def test_write_enhanced_file_isolated(self):
        """Test isolated file writing"""
        file_path = os.path.join(self.temp_dir, "isolated_test.bin")
        
        # Mock the generator class to return a mock generator
        mock_isolated_generator = MockGenerator(output_dir=self.temp_dir)
        self.mock_generator_class.return_value = mock_isolated_generator
        
        self.file_writer._write_enhanced_file_isolated(
            path=file_path,
            num_records=5,
            file_start_seq=10,
            output_format=OutputFormat.BINARY,
            use_gpu_batches=False,
            batch_size=1000,
            record_type_ratio=None,
            default_record_type=RecordType.UPDATE
        )
        
        # Verify generator class was called with correct parameters
        self.mock_generator_class.assert_called_with(
            schema_dict=self.mock_schema,
            output_dir=os.path.dirname(file_path) or ".",
            default_record_type=RecordType.UPDATE,
            enable_gpu=False,
            logger=self.mock_logger
        )

    def test_generate_multiple_files_enhanced_async(self):
        """Test async version of multiple file generation"""
        async def run_test():
            with patch.object(self.file_writer, 'generate_multiple_files_enhanced') as mock_sync:
                mock_sync.return_value = ["file1.bin", "file2.bin"]
                
                result = await self.file_writer.generate_multiple_files_enhanced_async(
                    generator=self.mock_generator,
                    num_files=2,
                    records_per_file=100
                )
                
                self.assertEqual(result, ["file1.bin", "file2.bin"])
                mock_sync.assert_called_once()
        
        # Run the async test
        asyncio.run(run_test())

    def test_error_logging(self):
        """Test that errors are properly logged"""
        # Test with generator that raises exception
        failing_generator = Mock()
        failing_generator.generate_enhanced_record.side_effect = Exception("Test error")
        
        file_path = os.path.join(self.temp_dir, "error_test.bin")
        
        # This should not raise an exception but should log errors
        self.file_writer.write_records_enhanced(
            generator=failing_generator,
            path=file_path,
            num_records=2,
            output_format=OutputFormat.BINARY
        )
        
        # Verify error was logged
        self.mock_logger.error.assert_called()

    def test_progress_callback_error_handling(self):
        """Test that progress callback errors are handled gracefully"""
        file_path = os.path.join(self.temp_dir, "progress_error_test.bin")
        
        # Progress callback that raises exception
        def failing_callback(current, total):
            raise Exception("Progress callback error")
        
        # This should not raise an exception
        self.file_writer.write_records_enhanced(
            generator=self.mock_generator,
            path=file_path,
            num_records=1001,  # Ensure progress callback is called
            output_format=OutputFormat.BINARY,
            progress_callback=failing_callback
        )
        
        # Verify warning was logged
        self.mock_logger.warning.assert_called()

    def test_json_write_error_handling(self):
        """Test JSON writing error handling"""
        file_path = os.path.join(self.temp_dir, "json_error_test.json")
        
        # Mock formatter that raises exception
        self.mock_generator.formatter.prepare_json_array_data = Mock(
            side_effect=Exception("JSON prep error")
        )
        
        self.file_writer.write_records_enhanced(
            generator=self.mock_generator,
            path=file_path,
            num_records=2,
            output_format=OutputFormat.JSON
        )
        
        # Verify errors were logged
        self.mock_logger.error.assert_called()


class TestTelemetryFileWriterIntegration(unittest.TestCase):
    """Integration tests for TelemetryFileWriter"""
    
    def setUp(self):
        """Set up integration test fixtures"""
        self.temp_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.temp_dir)

    def test_end_to_end_binary_file_creation(self):
        """Test complete binary file creation flow"""
        # This would require actual generator implementation
        # For now, we'll test the structure
        mock_generator_class = Mock(return_value=MockGenerator(self.temp_dir))
        mock_schema = {"version": "1.0"}
        
        writer = TelemetryFileWriter(
            generator_class=mock_generator_class,
            schema=mock_schema
        )
        
        generator = MockGenerator(self.temp_dir)
        file_path = os.path.join(self.temp_dir, "integration_test.bin")
        
        writer.write_records_enhanced(
            generator=generator,
            path=file_path,
            num_records=10,
            output_format=OutputFormat.BINARY
        )
        
        # Verify file was created with expected size
        self.assertTrue(os.path.exists(file_path))
        file_size = os.path.getsize(file_path)
        expected_size = 10 * len(b'binary_data')
        self.assertEqual(file_size, expected_size)


if __name__ == '__main__':
    # Configure logging for tests
    logging.basicConfig(level=logging.DEBUG)
    
    # Run tests
    unittest.main()