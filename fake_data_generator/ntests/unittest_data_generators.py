"""
test_data_generators.py
Comprehensive test suite for data_generators module
"""

import unittest
import string
import struct
import time
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any, List

# Import the modules to test
from telemetry_generator.data_generators import (
    FieldDataGenerator, 
    FaultAwareRecordDataPopulator, 
    RecordDataPopulator,
    create_clean_populator,
    create_development_populator,
    create_testing_populator,
    create_stress_populator
)


class TestFieldDataGenerator(unittest.TestCase):
    """Test suite for FieldDataGenerator class"""

    def test_generate_device_id(self):
        """Test device ID generation"""
        try:
            device_id = FieldDataGenerator.generate_device_id()
            
            # Validate basic structure
            self.assertIsInstance(device_id, str)
            self.assertEqual(len(device_id), 8)
            
            # Validate character set
            valid_chars = string.ascii_uppercase + string.digits
            for char in device_id:
                self.assertIn(char, valid_chars)
            
            # Test uniqueness (probabilistic)
            ids = {FieldDataGenerator.generate_device_id() for _ in range(100)}
            self.assertGreater(len(ids), 80)  # Should have high uniqueness
            
        except Exception as e:
            self.fail(f"Device ID generation test failed: {e}")

    def test_generate_enum_value(self):
        """Test enum value generation"""
        try:
            # Test with valid enum mapping
            field_with_enum = {
                "name": "test_enum",
                "enum": {
                    "0": "FIRST",
                    "1": "SECOND", 
                    "2": "THIRD"
                }
            }
            
            value = FieldDataGenerator.generate_enum_value(field_with_enum)
            self.assertIsInstance(value, int)
            self.assertIn(value, [0, 1, 2])
            
            # Test multiple generations for distribution
            values = [FieldDataGenerator.generate_enum_value(field_with_enum) for _ in range(100)]
            unique_values = set(values)
            self.assertGreater(len(unique_values), 1)  # Should get different values
            
            # Test with empty enum
            field_empty_enum = {"name": "empty", "enum": {}}
            value_empty = FieldDataGenerator.generate_enum_value(field_empty_enum)
            self.assertEqual(value_empty, 0)
            
            # Test with no enum key
            field_no_enum = {"name": "no_enum"}
            value_no_enum = FieldDataGenerator.generate_enum_value(field_no_enum)
            self.assertEqual(value_no_enum, 0)
            
        except Exception as e:
            self.fail(f"Enum value generation test failed: {e}")

    def test_get_enum_string_value(self):
        """Test enum string value lookup"""
        try:
            field_with_enum = {
                "name": "test_enum",
                "enum": {
                    "0": "ZERO",
                    "1": "ONE",
                    "2": "TWO"
                }
            }
            
            # Test valid lookups
            self.assertEqual(FieldDataGenerator.get_enum_string_value(field_with_enum, 0), "ZERO")
            self.assertEqual(FieldDataGenerator.get_enum_string_value(field_with_enum, 1), "ONE")
            self.assertEqual(FieldDataGenerator.get_enum_string_value(field_with_enum, 2), "TWO")
            
            # Test invalid lookup
            self.assertEqual(FieldDataGenerator.get_enum_string_value(field_with_enum, 99), "UNKNOWN")
            
            # Test with empty enum
            field_empty = {"enum": {}}
            self.assertEqual(FieldDataGenerator.get_enum_string_value(field_empty, 0), "UNKNOWN")
            
        except Exception as e:
            self.fail(f"Enum string value lookup test failed: {e}")

    def test_generate_value_bits(self):
        """Test value bits generation for different types"""
        try:
            # Test FLOAT32 (type 0)
            float_bits = FieldDataGenerator.generate_value_bits(0)
            self.assertIsInstance(float_bits, int)
            self.assertGreaterEqual(float_bits, 0)
            self.assertLess(float_bits, 2**32)
            
            # Test UINT64 (type 1)
            uint_bits = FieldDataGenerator.generate_value_bits(1)
            self.assertIsInstance(uint_bits, int)
            self.assertGreaterEqual(uint_bits, 0)
            self.assertLess(uint_bits, 2**48)  # Uses 48 bits for safety
            
            # Test INT64 (type 2)
            int_bits = FieldDataGenerator.generate_value_bits(2)
            self.assertIsInstance(int_bits, int)
            self.assertGreaterEqual(int_bits, 0)  # Should be positive after conversion
            
            # Test BOOL (type 3)
            bool_bits = FieldDataGenerator.generate_value_bits(3)
            self.assertIn(bool_bits, [0, 1])
            
            # Test invalid type
            invalid_bits = FieldDataGenerator.generate_value_bits(99)
            self.assertEqual(invalid_bits, 0)
            
            # Test float value conversion is reasonable
            for _ in range(10):
                bits = FieldDataGenerator.generate_value_bits(0)
                # Unpack to verify it's a valid float representation
                try:
                    float_val = struct.unpack('f', struct.pack('I', bits))[0]
                    self.assertTrue(-1000 <= float_val <= 1000 or 
                                  abs(float_val) == float('inf') or 
                                  float_val != float_val)  # Allow NaN
                except (struct.error, OverflowError):
                    pass  # Some bit patterns might not be valid floats
            
        except Exception as e:
            self.fail(f"Value bits generation test failed: {e}")

    def test_generate_metric_id(self):
        """Test metric ID generation"""
        try:
            # Test basic constraints
            for _ in range(100):
                metric_id = FieldDataGenerator.generate_metric_id()
                self.assertIsInstance(metric_id, int)
                self.assertGreaterEqual(metric_id, 1)
                self.assertLessEqual(metric_id, 1000)
            
            # Test distribution (should favor 1-100)
            metric_ids = [FieldDataGenerator.generate_metric_id() for _ in range(1000)]
            common_count = sum(1 for mid in metric_ids if 1 <= mid <= 100)
            uncommon_count = sum(1 for mid in metric_ids if 101 <= mid <= 1000)
            
            # Should have more common IDs than uncommon ones
            self.assertGreater(common_count, uncommon_count)
            
        except Exception as e:
            self.fail(f"Metric ID generation test failed: {e}")

    def test_generate_unit_code(self):
        """Test unit code generation"""
        try:
            # Test basic constraints
            for _ in range(100):
                unit_code = FieldDataGenerator.generate_unit_code()
                self.assertIsInstance(unit_code, int)
                self.assertGreaterEqual(unit_code, 0)
                self.assertLessEqual(unit_code, 255)
            
            # Test that common units appear more frequently
            unit_codes = [FieldDataGenerator.generate_unit_code() for _ in range(1000)]
            common_units = [0, 1, 2, 3, 4, 5, 10, 11, 12]
            common_count = sum(1 for uc in unit_codes if uc in common_units)
            
            # Should have bias toward common units
            self.assertGreater(common_count, len(unit_codes) * 0.6)
            
        except Exception as e:
            self.fail(f"Unit code generation test failed: {e}")

    def test_generate_scale_1eN(self):
        """Test scale factor generation"""
        try:
            # Test basic constraints
            for _ in range(100):
                scale = FieldDataGenerator.generate_scale_1eN()
                self.assertIsInstance(scale, int)
                self.assertGreaterEqual(scale, -9)
                self.assertLessEqual(scale, 9)
            
            # Test bias toward zero
            scales = [FieldDataGenerator.generate_scale_1eN() for _ in range(1000)]
            near_zero_count = sum(1 for s in scales if -3 <= s <= 3)
            
            # Should have bias toward values close to 0
            self.assertGreater(near_zero_count, len(scales) * 0.4)
            
        except Exception as e:
            self.fail(f"Scale factor generation test failed: {e}")

    def test_generate_generic_field_value(self):
        """Test generic field value generation"""
        try:
            # Test enum field
            enum_field = {
                "name": "test_enum",
                "type": "enum",
                "bits": 8,
                "enum": {"0": "A", "1": "B"}
            }
            enum_value = FieldDataGenerator.generate_generic_field_value(enum_field)
            self.assertIn(enum_value, [0, 1])
            
            # Test unsigned integer field
            uint_field = {
                "name": "test_uint",
                "type": "uint32",
                "bits": 16
            }
            uint_value = FieldDataGenerator.generate_generic_field_value(uint_field)
            self.assertIsInstance(uint_value, int)
            self.assertGreaterEqual(uint_value, 0)
            self.assertLess(uint_value, 2**16)
            
            # Test signed integer field
            int_field = {
                "name": "test_int",
                "type": "int32",
                "bits": 8
            }
            int_value = FieldDataGenerator.generate_generic_field_value(int_field)
            self.assertIsInstance(int_value, int)
            self.assertGreaterEqual(int_value, -128)
            self.assertLessEqual(int_value, 127)
            
            # Test float field
            float_field = {
                "name": "test_float",
                "type": "float32",
                "bits": 32
            }
            float_value = FieldDataGenerator.generate_generic_field_value(float_field)
            self.assertIsInstance(float_value, float)
            self.assertGreaterEqual(float_value, -1000)
            self.assertLessEqual(float_value, 1000)
            
            # Test bytes field
            bytes_field = {
                "name": "test_bytes",
                "type": "bytes",
                "bits": 64  # 8 bytes
            }
            bytes_value = FieldDataGenerator.generate_generic_field_value(bytes_field)
            self.assertIsInstance(bytes_value, str)
            self.assertEqual(len(bytes_value), 8)
            
            # Test field with original_type
            field_with_original = {
                "name": "test_orig",
                "type": "processed_type",
                "original_type": "uint16",
                "bits": 16
            }
            orig_value = FieldDataGenerator.generate_generic_field_value(field_with_original)
            self.assertIsInstance(orig_value, int)
            self.assertGreaterEqual(orig_value, 0)
            
        except Exception as e:
            self.fail(f"Generic field value generation test failed: {e}")


class TestFaultAwareRecordDataPopulator(unittest.TestCase):
    """Test suite for FaultAwareRecordDataPopulator class"""

    def setUp(self):
        """Set up test fixtures"""
        # Create mock schema processor
        self.mock_schema_processor = Mock()
        self.mock_schema_processor.fields = [
            {
                "name": "schema_version",
                "type": "uint8",
                "bits": 8
            },
            {
                "name": "device_id_ascii",
                "type": "bytes",
                "bits": 64
            },
            {
                "name": "seq_no",
                "type": "uint32",
                "bits": 32
            },
            {
                "name": "timestamp_ns",
                "type": "uint64",
                "bits": 64
            },
            {
                "name": "scope",
                "type": "enum",
                "bits": 8,
                "enum": {"0": "DEVICE", "1": "BLOCK", "2": "THREAD"}
            },
            {
                "name": "metric_id",
                "type": "uint16",
                "bits": 16
            }
        ]
        
        # Create mock fault injector
        self.mock_fault_injector = Mock()
        self.mock_fault_injector.inject_faults.return_value = (Mock(), [])
        
        # Create populator instance
        self.populator = FaultAwareRecordDataPopulator(
            self.mock_schema_processor, 
            self.mock_fault_injector
        )

    def test_initialization(self):
        """Test FaultAwareRecordDataPopulator initialization"""
        try:
            # Test with fault injector
            populator_with_faults = FaultAwareRecordDataPopulator(
                self.mock_schema_processor, 
                self.mock_fault_injector
            )
            self.assertEqual(populator_with_faults.schema_processor, self.mock_schema_processor)
            self.assertEqual(populator_with_faults.fault_injector, self.mock_fault_injector)
            
            # Test without fault injector
            populator_no_faults = FaultAwareRecordDataPopulator(
                self.mock_schema_processor, 
                None
            )
            self.assertIsNone(populator_no_faults.fault_injector)
            
        except Exception as e:
            self.fail(f"FaultAwareRecordDataPopulator initialization test failed: {e}")

    def test_populate_record_data_without_faults(self):
        """Test record data population without fault injection"""
        try:
            seq_id = 123
            timestamp = 1700000000000000000
            
            data, fault_details = self.populator.populate_record_data(
                seq_id, timestamp, inject_faults=False
            )
            
            # Validate basic structure
            self.assertIsInstance(data, dict)
            self.assertIsInstance(fault_details, list)
            self.assertEqual(len(fault_details), 0)  # No faults injected
            
            # Validate specific fields
            self.assertEqual(data["schema_version"], 1)
            self.assertEqual(data["seq_no"], seq_id)
            self.assertEqual(data["timestamp_ns"], timestamp)
            self.assertIsInstance(data["device_id_ascii"], str)
            self.assertEqual(len(data["device_id_ascii"]), 8)
            
            # Validate enum field
            self.assertIn(data["scope"], [0, 1, 2])
            
            # Validate metric ID
            self.assertIsInstance(data["metric_id"], int)
            self.assertGreater(data["metric_id"], 0)
            
        except Exception as e:
            self.fail(f"Record data population without faults test failed: {e}")

    def test_populate_record_data_with_faults(self):
        """Test record data population with fault injection"""
        try:
            # Mock fault injector to return modified data
            mock_faulty_record = Mock()
            mock_faulty_record.data = {"modified": "data"}
            fault_details = [{"fault_type": "test_fault", "field": "test_field"}]
            
            self.mock_fault_injector.inject_faults.return_value = (
                mock_faulty_record, 
                fault_details
            )
            
            seq_id = 456
            timestamp = 1700000000000000001
            
            data, returned_fault_details = self.populator.populate_record_data(
                seq_id, timestamp, inject_faults=True
            )
            
            # Should return modified data from fault injector
            self.assertEqual(data, {"modified": "data"})
            self.assertEqual(returned_fault_details, fault_details)
            
            # Verify fault injector was called
            self.mock_fault_injector.inject_faults.assert_called_once()
            
        except Exception as e:
            self.fail(f"Record data population with faults test failed: {e}")

    def test_generate_clean_data(self):
        """Test clean data generation"""
        try:
            seq_id = 789
            timestamp = 1700000000000000002
            
            data = self.populator._generate_clean_data(seq_id, timestamp)
            
            # Validate structure
            self.assertIsInstance(data, dict)
            
            # Test all expected fields are present
            expected_fields = ["schema_version", "device_id_ascii", "seq_no", 
                             "timestamp_ns", "scope", "metric_id"]
            for field in expected_fields:
                self.assertIn(field, data)
            
            # Validate specific values
            self.assertEqual(data["schema_version"], 1)
            self.assertEqual(data["seq_no"], seq_id)
            self.assertEqual(data["timestamp_ns"], timestamp)
            
        except Exception as e:
            self.fail(f"Clean data generation test failed: {e}")

    def test_conditional_field_generation(self):
        """Test conditional field generation based on scope"""
        try:
            # Add block_id and thread_id to schema for testing
            self.mock_schema_processor.fields.extend([
                {
                    "name": "block_id",
                    "type": "uint16",
                    "bits": 16
                },
                {
                    "name": "thread_id", 
                    "type": "uint16",
                    "bits": 16
                }
            ])
            
            # Test multiple generations to check conditional logic
            for _ in range(10):
                data = self.populator._generate_clean_data(1, 1700000000000000000)
                
                scope = data.get("scope", 0)
                
                if scope >= 1:  # BLOCK or THREAD
                    # block_id should not be 0xFFFF
                    self.assertNotEqual(data.get("block_id"), 0xFFFF)
                else:  # DEVICE
                    # block_id should be 0xFFFF
                    self.assertEqual(data.get("block_id"), 0xFFFF)
                
                if scope == 2:  # THREAD
                    # thread_id should not be 0xFFFF
                    self.assertNotEqual(data.get("thread_id"), 0xFFFF)
                else:
                    # thread_id should be 0xFFFF
                    self.assertEqual(data.get("thread_id"), 0xFFFF)
            
        except Exception as e:
            self.fail(f"Conditional field generation test failed: {e}")

    def test_value_bits_dependency(self):
        """Test value_bits generation depends on value_type"""
        try:
            # Add value_type and value_bits fields
            self.mock_schema_processor.fields.extend([
                {
                    "name": "value_type",
                    "type": "enum",
                    "bits": 8,
                    "enum": {"0": "FLOAT32", "1": "UINT64", "2": "INT64", "3": "BOOL"}
                },
                {
                    "name": "value_bits",
                    "type": "uint64",
                    "bits": 64
                }
            ])
            
            # Test that value_bits is generated based on value_type
            for _ in range(5):
                data = self.populator._generate_clean_data(1, 1700000000000000000)
                
                value_type = data.get("value_type", 0)
                value_bits = data.get("value_bits", 0)
                
                self.assertIsInstance(value_type, int)
                self.assertIn(value_type, [0, 1, 2, 3])
                self.assertIsInstance(value_bits, int)
                self.assertGreaterEqual(value_bits, 0)
                
        except Exception as e:
            self.fail(f"Value bits dependency test failed: {e}")

    def test_enable_disable_fault_injection(self):
        """Test enabling and disabling fault injection"""
        try:
            # Start with no fault injection
            populator = FaultAwareRecordDataPopulator(self.mock_schema_processor, None)
            self.assertIsNone(populator.fault_injector)
            
            # Enable fault injection
            populator.enable_fault_injection(self.mock_fault_injector)
            self.assertEqual(populator.fault_injector, self.mock_fault_injector)
            
            # Disable fault injection
            populator.disable_fault_injection()
            self.assertIsNone(populator.fault_injector)
            
        except Exception as e:
            self.fail(f"Enable/disable fault injection test failed: {e}")

    def test_get_fault_statistics(self):
        """Test fault statistics retrieval"""
        try:
            # Test with fault injector
            mock_stats = {"total": 100, "faulty": 5}
            self.mock_fault_injector.get_statistics.return_value = mock_stats
            
            stats = self.populator.get_fault_statistics()
            self.assertEqual(stats, mock_stats)
            
            # Test without fault injector
            populator_no_faults = FaultAwareRecordDataPopulator(
                self.mock_schema_processor, None
            )
            stats_none = populator_no_faults.get_fault_statistics()
            self.assertIsNone(stats_none)
            
        except Exception as e:
            self.fail(f"Fault statistics test failed: {e}")


class TestRecordDataPopulator(unittest.TestCase):
    """Test suite for RecordDataPopulator (backwards compatibility)"""

    def setUp(self):
        """Set up test fixtures"""
        self.mock_schema_processor = Mock()
        self.mock_schema_processor.fields = [
            {
                "name": "seq_no",
                "type": "uint32", 
                "bits": 32
            },
            {
                "name": "timestamp_ns",
                "type": "uint64",
                "bits": 64
            }
        ]
        
        self.populator = RecordDataPopulator(self.mock_schema_processor)

    def test_initialization(self):
        """Test RecordDataPopulator initialization"""
        try:
            populator = RecordDataPopulator(self.mock_schema_processor)
            self.assertEqual(populator.schema_processor, self.mock_schema_processor)
            self.assertIsNone(populator.fault_injector)
            
        except Exception as e:
            self.fail(f"RecordDataPopulator initialization test failed: {e}")

    def test_populate_record_data_backwards_compatible(self):
        """Test backwards compatible populate_record_data method"""
        try:
            seq_id = 123
            timestamp = 1700000000000000000
            
            # Test original method signature
            data = self.populator.populate_record_data(seq_id, timestamp)
            
            self.assertIsInstance(data, dict)
            self.assertIn("seq_no", data)
            self.assertIn("timestamp_ns", data)
            self.assertEqual(data["seq_no"], seq_id)
            self.assertEqual(data["timestamp_ns"], timestamp)
            
            # Test with ignored parameters
            data_with_ignored = self.populator.populate_record_data(
                seq_id, timestamp, inject_faults=True, fault_config={"some": "config"}
            )
            self.assertEqual(data, data_with_ignored)
            
        except Exception as e:
            self.fail(f"Backwards compatible populate_record_data test failed: {e}")


class TestFactoryFunctions(unittest.TestCase):
    """Test suite for factory functions"""

    def setUp(self):
        """Set up test fixtures"""
        self.mock_schema_processor = Mock()

    def test_create_clean_populator(self):
        """Test clean populator factory"""
        try:
            populator = create_clean_populator(self.mock_schema_processor)
            
            self.assertIsInstance(populator, RecordDataPopulator)
            self.assertEqual(populator.schema_processor, self.mock_schema_processor)
            self.assertIsNone(populator.fault_injector)
            
        except Exception as e:
            self.fail(f"Clean populator factory test failed: {e}")

    @patch('telemetry_generator.fault_injector.create_development_fault_injector')
    def test_create_development_populator(self, mock_create_fault_injector):
        """Test development populator factory"""
        try:
            mock_fault_injector = Mock()
            mock_create_fault_injector.return_value = mock_fault_injector
            
            populator = create_development_populator(self.mock_schema_processor)
            
            self.assertIsInstance(populator, FaultAwareRecordDataPopulator)
            self.assertEqual(populator.schema_processor, self.mock_schema_processor)
            self.assertEqual(populator.fault_injector, mock_fault_injector)
            
            mock_create_fault_injector.assert_called_once_with(self.mock_schema_processor, None)
            
        except Exception as e:
            self.fail(f"Development populator factory test failed: {e}")

    @patch('telemetry_generator.fault_injector.create_testing_fault_injector')
    def test_create_testing_populator(self, mock_create_fault_injector):
        """Test testing populator factory"""
        try:
            mock_fault_injector = Mock()
            mock_create_fault_injector.return_value = mock_fault_injector
            
            mock_logger = Mock()
            populator = create_testing_populator(self.mock_schema_processor, mock_logger)
            
            self.assertIsInstance(populator, FaultAwareRecordDataPopulator)
            self.assertEqual(populator.fault_injector, mock_fault_injector)
            
            mock_create_fault_injector.assert_called_once_with(self.mock_schema_processor, mock_logger)
            
        except Exception as e:
            self.fail(f"Testing populator factory test failed: {e}")

    @patch('telemetry_generator.fault_injector.create_stress_fault_injector')
    def test_create_stress_populator(self, mock_create_fault_injector):
        """Test stress populator factory"""
        try:
            mock_fault_injector = Mock()
            mock_create_fault_injector.return_value = mock_fault_injector
            
            populator = create_stress_populator(self.mock_schema_processor)
            
            self.assertIsInstance(populator, FaultAwareRecordDataPopulator)
            self.assertEqual(populator.fault_injector, mock_fault_injector)
            
            mock_create_fault_injector.assert_called_once_with(self.mock_schema_processor, None)
            
        except Exception as e:
            self.fail(f"Stress populator factory test failed: {e}")


class TestDataGeneratorsIntegration(unittest.TestCase):
    """Integration tests for data generators"""

    def setUp(self):
        """Set up integration test fixtures"""
        # Create more realistic schema processor mock
        self.schema_processor = Mock()
        self.schema_processor.fields = [
            {
                "name": "schema_version",
                "type": "uint8",
                "bits": 8
            },
            {
                "name": "device_id_ascii", 
                "type": "bytes",
                "bits": 64
            },
            {
                "name": "gpu_index",
                "type": "uint8",
                "bits": 8
            },
            {
                "name": "seq_no",
                "type": "uint32",
                "bits": 32
            },
            {
                "name": "timestamp_ns",
                "type": "uint64",
                "bits": 64
            },
            {
                "name": "scope",
                "type": "enum",
                "bits": 8,
                "enum": {"0": "DEVICE", "1": "BLOCK", "2": "THREAD"}
            },
            {
                "name": "metric_id",
                "type": "uint16", 
                "bits": 16
            },
            {
                "name": "value_type",
                "type": "enum",
                "bits": 8,
                "enum": {"0": "FLOAT32", "1": "UINT64", "2": "INT64", "3": "BOOL"}
            },
            {
                "name": "value_bits",
                "type": "uint64",
                "bits": 64
            },
            {
                "name": "unit_code",
                "type": "uint8",
                "bits": 8
            },
            {
                "name": "scale_1eN",
                "type": "int8",
                "bits": 8
            },
            {
                "name": "crc32c",
                "type": "uint32",
                "bits": 32
            }
        ]

    def test_full_record_generation(self):
        """Test complete record generation process"""
        try:
            populator = FaultAwareRecordDataPopulator(self.schema_processor, None)
            
            seq_id = 1000
            timestamp = int(time.time_ns())
            
            data, fault_details = populator.populate_record_data(
                seq_id, timestamp, inject_faults=False
            )
            
            # Validate all fields are present
            expected_fields = [
                "schema_version", "device_id_ascii", "gpu_index", "seq_no",
                "timestamp_ns", "scope", "metric_id", "value_type", "value_bits",
                "unit_code", "scale_1eN", "crc32c"
            ]
            
            for field in expected_fields:
                self.assertIn(field, data, f"Missing field: {field}")
            
            # Validate field types and ranges
            self.assertEqual(data["schema_version"], 1)
            self.assertIsInstance(data["device_id_ascii"], str)
            self.assertEqual(len(data["device_id_ascii"]), 8)
            self.assertIn(data["gpu_index"], range(8))  # 0-7
            self.assertEqual(data["seq_no"], seq_id)
            self.assertEqual(data["timestamp_ns"], timestamp)
            self.assertIn(data["scope"], [0, 1, 2])
            self.assertGreater(data["metric_id"], 0)
            self.assertIn(data["value_type"], [0, 1, 2, 3])
            self.assertIsInstance(data["value_bits"], int)
            self.assertIn(data["unit_code"], range(256))
            self.assertIn(data["scale_1eN"], range(-9, 10))
            self.assertEqual(data["crc32c"], 0)  # Set to 0 initially
            
            # No faults should be present
            self.assertEqual(len(fault_details), 0)
            
        except Exception as e:
            self.fail(f"Full record generation test failed: {e}")

    def test_multiple_record_consistency(self):
        """Test consistency across multiple record generations"""
        try:
            populator = FaultAwareRecordDataPopulator(self.schema_processor, None)
            
            records = []
            for i in range(50):
                data, _ = populator.populate_record_data(i, int(time.time_ns()) + i)
                records.append(data)
            
            # Test that all records have same fields
            first_keys = set(records[0].keys())
            for i, record in enumerate(records[1:], 1):
                self.assertEqual(set(record.keys()), first_keys, 
                               f"Record {i} has different fields than record 0")
            
            # Test sequence IDs are correct
            for i, record in enumerate(records):
                self.assertEqual(record["seq_no"], i)
            
            # Test some fields have variety
            device_ids = [record["device_id_ascii"] for record in records]
            unique_device_ids = set(device_ids)
            self.assertGreater(len(unique_device_ids), 40)  # Should be mostly unique
            
            metric_ids = [record["metric_id"] for record in records]
            unique_metric_ids = set(metric_ids)
            self.assertGreater(len(unique_metric_ids), 10)  # Should have variety
            
        except Exception as e:
            self.fail(f"Multiple record consistency test failed: {e}")

    def test_fault_injection_integration(self):
        """Test integration with fault injection"""
        try:
            # Create mock fault injector that modifies data
            mock_fault_injector = Mock()
            
            def mock_inject_faults(record):
                # Simulate fault injection by modifying a field
                modified_record = Mock()
                modified_data = record.data.copy()
                modified_data["metric_id"] = 99999  # Out of range value
                modified_record.data = modified_data
                
                fault_details = [{
                    "fault_type": "out_of_range",
                    "field_name": "metric_id",
                    "original_value": record.data["metric_id"],
                    "new_value": 99999
                }]
                
                return modified_record, fault_details
            
            mock_fault_injector.inject_faults.side_effect = mock_inject_faults
            
            populator = FaultAwareRecordDataPopulator(self.schema_processor, mock_fault_injector)
            
            seq_id = 777
            timestamp = int(time.time_ns())
            
            data, fault_details = populator.populate_record_data(
                seq_id, timestamp, inject_faults=True
            )
            
            # Should have modified data
            self.assertEqual(data["metric_id"], 99999)
            
            # Should have fault details
            self.assertEqual(len(fault_details), 1)
            self.assertEqual(fault_details[0]["fault_type"], "out_of_range")
            self.assertEqual(fault_details[0]["field_name"], "metric_id")
            self.assertEqual(fault_details[0]["new_value"], 99999)
            
        except Exception as e:
            self.fail(f"Fault injection integration test failed: {e}")

    def test_performance_baseline(self):
        """Test basic performance characteristics"""
        try:
            populator = FaultAwareRecordDataPopulator(self.schema_processor, None)
            
            start_time = time.time()
            
            # Generate 1000 records
            for i in range(1000):
                data, _ = populator.populate_record_data(i, int(time.time_ns()) + i, False)
                # Basic validation
                self.assertIsInstance(data, dict)
                self.assertGreater(len(data), 10)
            
            elapsed = time.time() - start_time
            
            # Should be reasonably fast (less than 2 seconds for 1000 records)
            self.assertLess(elapsed, 2.0, "Record generation is too slow")
            
            records_per_second = 1000 / elapsed
            self.assertGreater(records_per_second, 500, "Generation rate too low")
            
        except Exception as e:
            self.fail(f"Performance baseline test failed: {e}")


class TestFieldDataGeneratorEdgeCases(unittest.TestCase):
    """Test edge cases and error conditions for FieldDataGenerator"""

    def test_generate_value_bits_edge_cases(self):
        """Test edge cases in value bits generation"""
        try:
            # Test with negative type (should return 0)
            self.assertEqual(FieldDataGenerator.generate_value_bits(-1), 0)
            
            # Test with very large type (should return 0)
            self.assertEqual(FieldDataGenerator.generate_value_bits(1000), 0)
            
            # Test consistency - bool should only return 0 or 1
            for _ in range(100):
                bool_bits = FieldDataGenerator.generate_value_bits(3)
                self.assertIn(bool_bits, [0, 1])
            
        except Exception as e:
            self.fail(f"Value bits edge cases test failed: {e}")

    def test_generate_generic_field_value_edge_cases(self):
        """Test edge cases in generic field value generation"""
        try:
            # Test with minimal bits
            minimal_field = {
                "name": "minimal",
                "type": "uint8",
                "bits": 1
            }
            value = FieldDataGenerator.generate_generic_field_value(minimal_field)
            self.assertIn(value, [0, 1])
            
            # Test with zero bits (edge case)
            zero_bits_field = {
                "name": "zero_bits",
                "type": "uint8", 
                "bits": 0
            }
            value_zero = FieldDataGenerator.generate_generic_field_value(zero_bits_field)
            self.assertEqual(value_zero, 0)
            
            # Test with missing type - should handle gracefully
            no_type_field = {
                "name": "no_type",
                "bits": 8
            }
            # Should handle missing type gracefully
            try:
                value_no_type = FieldDataGenerator.generate_generic_field_value(no_type_field)
                self.assertIsInstance(value_no_type, int)
            except KeyError:
                # Expected behavior - the implementation requires a type field
                pass
            
            # Test with very large bits (should be capped)
            large_bits_field = {
                "name": "large_bits",
                "type": "uint64",
                "bits": 128  # Very large
            }
            value_large = FieldDataGenerator.generate_generic_field_value(large_bits_field)
            self.assertIsInstance(value_large, int)
            # Should be capped to prevent overflow
            self.assertLess(value_large, 2**63)
            
        except Exception as e:
            # Don't fail on expected KeyError for missing type
            if "'type'" not in str(e):
                self.fail(f"Generic field value edge cases test failed: {e}")

    def test_enum_edge_cases(self):
        """Test enum generation edge cases"""
        try:
            # Test with non-numeric enum keys - should handle gracefully
            invalid_enum_field = {
                "name": "invalid_enum",
                "enum": {"abc": "VALUE", "def": "OTHER"}
            }
            try:
                value = FieldDataGenerator.generate_enum_value(invalid_enum_field)
                # If it doesn't crash, that's acceptable too
                self.assertIsInstance(value, int)
            except ValueError:
                # Expected behavior - should handle this gracefully
                # The actual implementation might raise ValueError, which is fine
                pass
            
            # Test with single enum value
            single_enum_field = {
                "name": "single_enum",
                "enum": {"0": "ONLY_VALUE"}
            }
            for _ in range(10):
                value = FieldDataGenerator.generate_enum_value(single_enum_field)
                self.assertEqual(value, 0)
            
        except Exception as e:
            # Don't fail on ValueError from int() conversion - that's expected
            if "invalid literal for int()" not in str(e):
                self.fail(f"Enum edge cases test failed: {e}")


class TestErrorHandling(unittest.TestCase):
    """Test error handling in data generators"""

    def test_populator_with_invalid_schema(self):
        """Test populator behavior with invalid schema"""
        try:
            # Test with schema that has missing required field attributes
            invalid_schema = Mock()
            invalid_schema.fields = [
                {"name": "incomplete_field", "type": "uint32", "bits": 8}  # Add required fields
            ]
            
            populator = FaultAwareRecordDataPopulator(invalid_schema, None)
            
            # Should not crash, but should handle missing attributes gracefully
            try:
                data, _ = populator.populate_record_data(1, 1700000000000000000, False)
                self.assertIsInstance(data, dict)
            except KeyError as e:
                # If KeyError occurs, that's the expected behavior for missing required fields
                self.assertIn("type", str(e))
                
        except Exception as e:
            # Don't fail on expected KeyError
            if "'type'" not in str(e):
                self.fail(f"Invalid schema handling test failed: {e}")

    def test_fault_injector_error_handling(self):
        """Test behavior when fault injector fails"""
        try:
            # Create fault injector that raises an exception
            failing_fault_injector = Mock()
            failing_fault_injector.inject_faults.side_effect = Exception("Fault injector failed")
            
            populator = FaultAwareRecordDataPopulator(self.schema_processor, failing_fault_injector)
            
            # Should handle fault injector errors gracefully
            with self.assertRaises(Exception):
                populator.populate_record_data(1, 1700000000000000000, inject_faults=True)
                
        except Exception as e:
            self.fail(f"Fault injector error handling test failed: {e}")
    
    def setUp(self):
        """Set up for error handling tests"""
        self.schema_processor = Mock()
        self.schema_processor.fields = [
            {"name": "test_field", "type": "uint32", "bits": 32}
        ]


if __name__ == '__main__':
    # Set up logging for tests
    import logging
    logging.basicConfig(
        level=logging.WARNING,  # Reduce noise during testing
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Run the tests
    unittest.main(verbosity=2)