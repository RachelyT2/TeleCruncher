"""
test_utilities.py
Comprehensive test suite for utilities module
"""

import unittest
import tempfile
import os
import json
import logging
import time
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any, List

# Import the modules to test
from telemetry_generator.utilities import TelemetryUtilities, BenchmarkRunner, FactoryMethods
from telemetry_generator.types_and_enums import OutputFormat


class TestTelemetryUtilities(unittest.TestCase):
    """Test suite for TelemetryUtilities class"""

    def setUp(self):
        """Set up test fixtures before each test method"""
        # Create mock schema processor
        self.mock_schema_processor = Mock()
        self.mock_schema_processor.schema_name = "test_schema"
        self.mock_schema_processor.endianness = "little"
        self.mock_schema_processor.total_bits = 128
        self.mock_schema_processor.validation = {"strict": True}
        self.mock_schema_processor.fields = [
            {
                "name": "field1",
                "type": "uint32",
                "bits": 32,
                "start_bit": 0,
                "end_bit": 31,
                "desc": "First field"
            },
            {
                "name": "field2", 
                "type": "uint64",
                "bits": 64,
                "start_bit": 32,
                "end_bit": 95,
                "desc": "Second field"
            },
            {
                "name": "field3",
                "type": "uint32",
                "bits": 32,
                "start_bit": 96,
                "end_bit": 127,
                "desc": "Third field"
            }
        ]
        
        # Create utilities instance
        self.utilities = TelemetryUtilities(self.mock_schema_processor)
        
        # Set up logging
        self.logger = logging.getLogger('test_utilities_logger')

    def test_initialization(self):
        """Test TelemetryUtilities initialization"""
        try:
            utils = TelemetryUtilities(self.mock_schema_processor)
            self.assertEqual(utils.schema_processor, self.mock_schema_processor)
        except Exception as e:
            self.fail(f"TelemetryUtilities initialization failed: {e}")

    def test_get_schema_info(self):
        """Test schema information retrieval"""
        try:
            schema_info = self.utilities.get_schema_info()
            
            # Validate basic structure
            self.assertIsInstance(schema_info, dict)
            self.assertIn("schema_name", schema_info)
            self.assertIn("endianness", schema_info)
            self.assertIn("total_bits", schema_info)
            self.assertIn("total_bytes", schema_info)
            self.assertIn("fields_count", schema_info)
            self.assertIn("validation", schema_info)
            self.assertIn("fields", schema_info)
            
            # Validate specific values
            self.assertEqual(schema_info["schema_name"], "test_schema")
            self.assertEqual(schema_info["endianness"], "little")
            self.assertEqual(schema_info["total_bits"], 128)
            self.assertEqual(schema_info["total_bytes"], 16)  # 128 / 8 = 16
            self.assertEqual(schema_info["fields_count"], 3)
            self.assertEqual(schema_info["validation"], {"strict": True})
            
            # Validate fields information
            self.assertIsInstance(schema_info["fields"], list)
            self.assertEqual(len(schema_info["fields"]), 3)
            
            # Check first field details
            field1 = schema_info["fields"][0]
            self.assertEqual(field1["name"], "field1")
            self.assertEqual(field1["type"], "uint32")
            self.assertEqual(field1["bits"], 32)
            self.assertEqual(field1["position"], "0-31")
            self.assertEqual(field1["description"], "First field")
            
        except Exception as e:
            self.fail(f"Schema info retrieval failed: {e}")

    def test_get_schema_info_with_missing_attributes(self):
        """Test schema info with missing schema processor attributes"""
        try:
            # Create minimal mock with missing attributes
            minimal_mock = Mock()
            minimal_mock.fields = [{"name": "test", "type": "uint32"}]
            
            utils = TelemetryUtilities(minimal_mock)
            schema_info = utils.get_schema_info()
            
            # Should use default values for missing attributes
            self.assertEqual(schema_info["schema_name"], "unknown")
            self.assertEqual(schema_info["endianness"], "little")
            self.assertEqual(schema_info["total_bits"], 0)
            self.assertEqual(schema_info["total_bytes"], 0)
            
        except Exception as e:
            self.fail(f"Schema info with missing attributes failed: {e}")

    def test_get_schema_info_with_malformed_fields(self):
        """Test schema info with malformed field data"""
        try:
            # Create mock with malformed fields
            malformed_mock = Mock()
            malformed_mock.schema_name = "test"
            malformed_mock.endianness = "big"
            malformed_mock.total_bits = 64
            malformed_mock.validation = {}
            malformed_mock.fields = [
                {"name": "good_field", "type": "uint32", "bits": 32},
                {},  # Empty field
                {"name": "partial_field"},  # Missing required attributes
                None  # Invalid field
            ]
            
            utils = TelemetryUtilities(malformed_mock)
            schema_info = utils.get_schema_info()
            
            # Should handle malformed fields gracefully
            self.assertIsInstance(schema_info["fields"], list)
            # Should continue processing despite malformed fields
            self.assertGreaterEqual(len(schema_info["fields"]), 1)
            
        except Exception as e:
            self.fail(f"Schema info with malformed fields failed: {e}")

    def test_get_schema_info_error_handling(self):
        """Test error handling in get_schema_info"""
        try:
            # Test with None schema processor
            with self.assertRaises((ValueError, RuntimeError)):
                utils = TelemetryUtilities(None)
                utils.get_schema_info()
                
        except Exception as e:
            self.fail(f"Error handling test failed: {e}")

    def test_estimate_storage_requirements_binary(self):
        """Test storage estimation for binary format"""
        try:
            num_records = 1000
            result = self.utilities.estimate_storage_requirements(
                num_records, OutputFormat.BINARY
            )
            
            self.assertIsInstance(result, dict)
            self.assertEqual(result["records"], num_records)
            self.assertEqual(result["format"], "binary")
            self.assertEqual(result["uncompressed_bytes"], 16000)  # 1000 * 16
            self.assertEqual(result["compressed_bytes"], 16000)
            self.assertAlmostEqual(result["uncompressed_mb"], 16000 / (1024 * 1024), places=6)
            self.assertEqual(result["compression_ratio"], 1.0)
            
        except Exception as e:
            self.fail(f"Binary storage estimation failed: {e}")

    def test_estimate_storage_requirements_json(self):
        """Test storage estimation for JSON format"""
        try:
            num_records = 1000
            result = self.utilities.estimate_storage_requirements(
                num_records, OutputFormat.JSON
            )
            
            self.assertEqual(result["format"], "json")
            self.assertEqual(result["uncompressed_bytes"], 64000)  # 1000 * 16 * 4
            
        except Exception as e:
            self.fail(f"JSON storage estimation failed: {e}")

    def test_estimate_storage_requirements_influx(self):
        """Test storage estimation for InfluxDB format"""
        try:
            num_records = 1000
            result = self.utilities.estimate_storage_requirements(
                num_records, OutputFormat.INFLUX_LINE
            )
            
            self.assertEqual(result["format"], "influx_line")
            self.assertEqual(result["uncompressed_bytes"], 48000)  # 1000 * 16 * 3
            
        except Exception as e:
            self.fail(f"InfluxDB storage estimation failed: {e}")

    def test_estimate_storage_requirements_with_compression(self):
        """Test storage estimation with compression"""
        try:
            num_records = 1000
            compression_ratio = 0.3  # 30% of original size
            result = self.utilities.estimate_storage_requirements(
                num_records, OutputFormat.BINARY, compression_ratio
            )
            
            self.assertEqual(result["compressed_bytes"], 4800)  # 16000 * 0.3
            self.assertEqual(result["compression_ratio"], 0.3)
            self.assertAlmostEqual(result["compressed_mb"], 4800 / (1024 * 1024), places=6)
            
        except Exception as e:
            self.fail(f"Storage estimation with compression failed: {e}")

    def test_estimate_storage_requirements_zero_records(self):
        """Test storage estimation with zero records"""
        try:
            result = self.utilities.estimate_storage_requirements(0)
            
            self.assertEqual(result["records"], 0)
            self.assertEqual(result["uncompressed_bytes"], 0)
            self.assertEqual(result["compressed_bytes"], 0)
            self.assertEqual(result["uncompressed_mb"], 0)
            self.assertEqual(result["compressed_mb"], 0)
            
        except Exception as e:
            self.fail(f"Zero records storage estimation failed: {e}")

    def test_estimate_storage_requirements_error_handling(self):
        """Test error handling in storage estimation"""
        try:
            # Create utilities with invalid schema processor
            invalid_mock = Mock()
            invalid_mock.fields = None  # This should cause an error in get_schema_info
            
            utils = TelemetryUtilities(invalid_mock)
            
            with self.assertRaises(RuntimeError):
                utils.estimate_storage_requirements(1000)
                
        except Exception as e:
            self.fail(f"Storage estimation error handling test failed: {e}")


class TestBenchmarkRunner(unittest.TestCase):
    """Test suite for BenchmarkRunner class"""

    def setUp(self):
        """Set up test fixtures"""
        # Create mock generator
        self.mock_generator = Mock()
        self.mock_generator.generate_enhanced_record.return_value = ("record", [])
        self.mock_generator.schema_processor = Mock()
        self.mock_generator.gpu_generator = Mock()
        
        # Create mock GPU generator
        self.mock_gpu_generator = Mock()
        
        # Create benchmark runner
        self.benchmark_runner = BenchmarkRunner(self.mock_generator, self.mock_gpu_generator)
        
        # Set up logging
        self.logger = logging.getLogger('test_benchmark_logger')

    def test_initialization(self):
        """Test BenchmarkRunner initialization"""
        try:
            runner = BenchmarkRunner(self.mock_generator)
            self.assertEqual(runner.generator, self.mock_generator)
            self.assertIsNone(runner.gpu_generator)
            
            runner_with_gpu = BenchmarkRunner(self.mock_generator, self.mock_gpu_generator)
            self.assertEqual(runner_with_gpu.gpu_generator, self.mock_gpu_generator)
            
        except Exception as e:
            self.fail(f"BenchmarkRunner initialization failed: {e}")

    def test_benchmark_generation_speed_regular(self):
        """Test regular generation speed benchmark"""
        try:
            # Mock a slow record generation to ensure measurable time
            def slow_generate():
                time.sleep(0.001)  # 1ms delay
                return ("record", [])
            
            self.mock_generator.generate_enhanced_record.side_effect = slow_generate
            
            result = self.benchmark_runner.benchmark_generation_speed(
                test_records=10, use_gpu=False
            )
            
            self.assertIsInstance(result, dict)
            self.assertIn("regular_records_per_sec", result)
            self.assertIsInstance(result["regular_records_per_sec"], (int, float))
            self.assertGreater(result["regular_records_per_sec"], 0)
            
            # Verify that generate_enhanced_record was called correct number of times
            self.assertEqual(self.mock_generator.generate_enhanced_record.call_count, 10)
            
        except Exception as e:
            self.fail(f"Regular benchmark test failed: {e}")

    def test_benchmark_generation_speed_very_fast(self):
        """Test benchmark with very fast generation (edge case)"""
        try:
            # Mock very fast generation (no delay)
            self.mock_generator.generate_enhanced_record.return_value = ("record", [])
            
            result = self.benchmark_runner.benchmark_generation_speed(
                test_records=10, use_gpu=False
            )
            
            self.assertIn("regular_records_per_sec", result)
            # Should handle very fast generation (may return inf)
            self.assertGreaterEqual(result["regular_records_per_sec"], 0)
            
        except Exception as e:
            self.fail(f"Fast benchmark test failed: {e}")

    @patch('telemetry_generator.gpu_batch_generator.GPUBatchGenerator')
    def test_benchmark_generation_speed_with_gpu(self, mock_gpu_batch_gen_class):
        """Test GPU generation speed benchmark"""
        try:
            # Mock GPU batch generator
            mock_gpu_batch_gen = Mock()
            mock_gpu_batch_gen.generate_batch_gpu_accelerated.return_value = ["record1", "record2"]
            mock_gpu_batch_gen_class.return_value = mock_gpu_batch_gen
            
            # Mock regular generation with measurable time
            def slow_generate():
                time.sleep(0.001)
                return ("record", [])
            
            self.mock_generator.generate_enhanced_record.side_effect = slow_generate
            
            result = self.benchmark_runner.benchmark_generation_speed(
                test_records=100, use_gpu=True, batch_size=10
            )
            
            self.assertIn("regular_records_per_sec", result)
            self.assertIn("gpu_records_per_sec", result)
            self.assertIn("gpu_speedup", result)
            
            # Verify GPU batch generator was used
            self.assertTrue(mock_gpu_batch_gen_class.called)
            
        except Exception as e:
            self.fail(f"GPU benchmark test failed: {e}")

    def test_benchmark_generation_speed_gpu_not_available(self):
        """Test GPU benchmark when GPU is not available"""
        try:
            # Set gpu_generator to None
            runner = BenchmarkRunner(self.mock_generator, None)
            
            result = runner.benchmark_generation_speed(
                test_records=10, use_gpu=True
            )
            
            # Should only contain regular results
            self.assertIn("regular_records_per_sec", result)
            self.assertNotIn("gpu_records_per_sec", result)
            self.assertNotIn("gpu_speedup", result)
            
        except Exception as e:
            self.fail(f"GPU not available test failed: {e}")

    @patch('telemetry_generator.gpu_batch_generator.GPUBatchGenerator')
    def test_benchmark_generation_speed_gpu_error(self, mock_gpu_batch_gen_class):
        """Test GPU benchmark with GPU error"""
        try:
            # Mock GPU batch generator to raise an exception
            mock_gpu_batch_gen_class.side_effect = Exception("GPU error")
            
            result = self.benchmark_runner.benchmark_generation_speed(
                test_records=10, use_gpu=True
            )
            
            # Should gracefully handle GPU error and return regular results
            self.assertIn("regular_records_per_sec", result)
            self.assertNotIn("gpu_records_per_sec", result)
            
        except Exception as e:
            self.fail(f"GPU error handling test failed: {e}")

    def test_benchmark_generation_speed_generator_error(self):
        """Test benchmark with generator error"""
        try:
            # Mock generator to raise an exception
            self.mock_generator.generate_enhanced_record.side_effect = Exception("Generator error")
            
            with self.assertRaises(RuntimeError):
                self.benchmark_runner.benchmark_generation_speed(test_records=10)
                
        except Exception as e:
            self.fail(f"Generator error handling test failed: {e}")

    def test_benchmark_generation_speed_zero_records(self):
        """Test benchmark with zero records"""
        try:
            result = self.benchmark_runner.benchmark_generation_speed(test_records=0)
            
            self.assertIn("regular_records_per_sec", result)
            # Should handle division by zero gracefully
            self.assertIsInstance(result["regular_records_per_sec"], (int, float))
            
        except Exception as e:
            self.fail(f"Zero records benchmark test failed: {e}")


class TestFactoryMethods(unittest.TestCase):
    """Test suite for FactoryMethods class"""

    def setUp(self):
        """Set up test fixtures"""
        # Create temporary directory and schema file
        self.temp_dir = tempfile.mkdtemp()
        self.schema_file = os.path.join(self.temp_dir, "test_schema.json")
        
        # Create test schema
        test_schema = {
            "schema_name": "factory_test_schema",
            "version": "1.0",
            "fields": []
        }
        
        with open(self.schema_file, 'w') as f:
            json.dump(test_schema, f)
        
        # Create mock generator class
        self.mock_generator_class = Mock()
        self.mock_generator_instance = Mock()
        self.mock_generator_class.return_value = self.mock_generator_instance
        
        self.logger = logging.getLogger('test_factory_logger')

    def tearDown(self):
        """Clean up after test"""
        try:
            os.unlink(self.schema_file)
            os.rmdir(self.temp_dir)
        except OSError:
            pass

    def test_from_cli_params_basic(self):
        """Test basic CLI parameters factory method"""
        try:
            result = FactoryMethods.from_cli_params(
                self.mock_generator_class,
                self.schema_file
            )
            
            # Verify generator class was called
            self.mock_generator_class.assert_called_once()
            
            # Check that schema_file was passed correctly
            call_args = self.mock_generator_class.call_args
            self.assertIn('schema_file', call_args[1])
            self.assertEqual(call_args[1]['schema_file'], self.schema_file)
            
            # Verify result is the mock instance
            self.assertEqual(result, self.mock_generator_instance)
            
        except Exception as e:
            self.fail(f"Basic CLI params test failed: {e}")

    def test_from_cli_params_with_kwargs(self):
        """Test CLI parameters with additional kwargs"""
        try:
            kwargs = {
                'gpu': True,
                'output_dir': '/tmp/test',
                'logger': self.logger,
                'extra_param': 'ignored'  # Should be filtered out
            }
            
            result = FactoryMethods.from_cli_params(
                self.mock_generator_class,
                self.schema_file,
                **kwargs
            )
            
            # Verify generator class was called with correct parameters
            call_args = self.mock_generator_class.call_args[1]
            self.assertEqual(call_args['schema_file'], self.schema_file)
            self.assertEqual(call_args['enable_gpu'], True)
            self.assertEqual(call_args['output_dir'], '/tmp/test')
            self.assertEqual(call_args['logger'], self.logger)
            self.assertNotIn('extra_param', call_args)
            
        except Exception as e:
            self.fail(f"CLI params with kwargs test failed: {e}")

    def test_from_cli_params_none_values_filtered(self):
        """Test that None values are filtered out"""
        try:
            kwargs = {
                'gpu': None,
                'output_dir': None,
                'logger': self.logger
            }
            
            FactoryMethods.from_cli_params(
                self.mock_generator_class,
                self.schema_file,
                **kwargs
            )
            
            # Verify None values were filtered out
            call_args = self.mock_generator_class.call_args[1]
            self.assertNotIn('enable_gpu', call_args)
            self.assertNotIn('output_dir', call_args)
            self.assertIn('logger', call_args)  # Non-None value should be included
            
        except Exception as e:
            self.fail(f"None values filtering test failed: {e}")

    def test_from_cli_params_generator_error(self):
        """Test error handling when generator class fails"""
        try:
            # Mock generator class to raise TypeError
            self.mock_generator_class.side_effect = TypeError("Invalid parameters")
            
            with self.assertRaises(ValueError):
                FactoryMethods.from_cli_params(
                    self.mock_generator_class,
                    self.schema_file
                )
                
        except Exception as e:
            self.fail(f"Generator error handling test failed: {e}")

    def test_from_cli_params_unexpected_error(self):
        """Test handling of unexpected errors"""
        try:
            # Mock generator class to raise unexpected error
            self.mock_generator_class.side_effect = RuntimeError("Unexpected error")
            
            with self.assertRaises(RuntimeError):
                FactoryMethods.from_cli_params(
                    self.mock_generator_class,
                    self.schema_file
                )
                
        except Exception as e:
            self.fail(f"Unexpected error handling test failed: {e}")

    def test_from_cli_params_minimal(self):
        """Test with minimal parameters"""
        try:
            result = FactoryMethods.from_cli_params(
                self.mock_generator_class,
                self.schema_file
            )
            
            # Should work with just the required schema path
            self.assertEqual(result, self.mock_generator_instance)
            
            # Verify minimal call
            call_args = self.mock_generator_class.call_args[1]
            self.assertEqual(len(call_args), 1)  # Only schema_file
            self.assertEqual(call_args['schema_file'], self.schema_file)
            
        except Exception as e:
            self.fail(f"Minimal parameters test failed: {e}")


class TestUtilitiesIntegration(unittest.TestCase):
    """Integration tests for utilities module"""

    def setUp(self):
        """Set up integration test fixtures"""
        # Create more realistic mock schema processor
        self.schema_processor = Mock()
        self.schema_processor.schema_name = "integration_test_schema"
        self.schema_processor.endianness = "big"
        self.schema_processor.total_bits = 256
        self.schema_processor.validation = {"version": "2.0"}
        self.schema_processor.fields = [
            {
                "name": "timestamp",
                "type": "uint64", 
                "bits": 64,
                "start_bit": 0,
                "end_bit": 63,
                "desc": "Timestamp field"
            },
            {
                "name": "data",
                "type": "bytes",
                "bits": 192,
                "start_bit": 64,
                "end_bit": 255,
                "desc": "Data payload"
            }
        ]

    def test_utilities_and_benchmark_integration(self):
        """Test integration between utilities and benchmark runner"""
        try:
            # Create utilities
            utilities = TelemetryUtilities(self.schema_processor)
            
            # Get schema info
            schema_info = utilities.get_schema_info()
            
            # Create mock generator that uses the schema
            mock_generator = Mock()
            mock_generator.schema_processor = self.schema_processor
            
            # Create benchmark runner
            benchmark = BenchmarkRunner(mock_generator)
            
            # Verify they work together
            self.assertEqual(schema_info["total_bytes"], 32)  # 256 / 8
            self.assertEqual(len(schema_info["fields"]), 2)
            
            # Test storage estimation
            storage = utilities.estimate_storage_requirements(1000)
            expected_size = 1000 * 32  # 1000 records * 32 bytes each
            self.assertEqual(storage["uncompressed_bytes"], expected_size)
            
        except Exception as e:
            self.fail(f"Integration test failed: {e}")

    def test_error_propagation(self):
        """Test that errors are properly propagated through the system"""
        try:
            # Create utilities with problematic schema processor
            bad_processor = Mock()
            bad_processor.fields = "not_a_list"  # Should cause error
            
            utilities = TelemetryUtilities(bad_processor)
            
            # Should raise appropriate error
            with self.assertRaises(RuntimeError):
                utilities.get_schema_info()
                
        except Exception as e:
            self.fail(f"Error propagation test failed: {e}")


if __name__ == '__main__':
    # Set up logging for tests
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Run the tests
    unittest.main(verbosity=2)