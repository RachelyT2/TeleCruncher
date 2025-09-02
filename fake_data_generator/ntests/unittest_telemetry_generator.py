# import unittest
# import json
# import tempfile
# import os
# import logging
# import asyncio
# from unittest.mock import Mock, patch, MagicMock, mock_open
# from dataclasses import dataclass
# from typing import Dict, Any, List

# # Import the modules to test
# from telemetry_generator import EnhancedTelemetryGeneratorPro
# from telemetry_generator.types_and_enums import RecordType, OutputFormat, TelemetryRecord
# from telemetry_generator.fault_injector import FaultInjector, FaultType, FaultConfig


# # Mock classes for testing
# @dataclass
# class MockBinarySchemaProcessor:
#     """Mock binary schema processor"""
#     def __init__(self, schema, types_file=None):
#         self.schema = schema
#         self.schema_name = "test_schema"
#         self.total_bits = 256
#         self.fields = ["device_id", "timestamp_ns", "metric_id", "value"]
#         self.fields_by_name = {
#             'device_id': {'bits': 32, 'type': 'uint32'},
#             'metric_id': {'bits': 16, 'type': 'uint16'},
#             'timestamp_ns': {'bits': 64, 'type': 'uint64'},
#             'value': {'type': 'float'}
#         }


# class MockBinaryRecordPacker:
#     """Mock binary record packer"""
#     def __init__(self, schema_processor):
#         self.schema_processor = schema_processor
    
#     def pack_record(self, data):
#         return b"packed_binary_data"


# class MockOutputFormatter:
#     """Mock output formatter"""
#     def __init__(self, schema_name):
#         self.schema_name = schema_name
    
#     def format_json(self, record):
#         return json.dumps({"record": "json_formatted"})
    
#     def format_ndjson(self, record):
#         return '{"record": "ndjson_formatted"}'
    
#     def format_influx_line(self, record, measurement="telemetry"):
#         return f"{measurement},device_id=123 value=75.5"


# class MockRecordDataPopulator:
#     """Mock record data populator"""
#     def __init__(self, schema_processor):
#         self.schema_processor = schema_processor
    
#     def populate_record_data(self, seq_id, timestamp):
#         return {
#             'device_id': 123,
#             'timestamp_ns': timestamp,
#             'metric_id': 42,
#             'value': 75.5
#         }


# class MockFaultAwareRecordDataPopulator:
#     """Mock fault-aware record data populator"""
#     def __init__(self, schema_processor, fault_injector):
#         self.schema_processor = schema_processor
#         self.fault_injector = fault_injector
    
#     def populate_record_data(self, seq_id, timestamp, inject_faults=False):
#         data = {
#             'device_id': 123,
#             'timestamp_ns': timestamp,
#             'metric_id': 42,
#             'value': 75.5
#         }
        
#         fault_details = []
#         if inject_faults:
#             fault_details = [{
#                 "fault_type": "out_of_range",
#                 "field_name": "value",
#                 "original_value": 75.5,
#                 "new_value": 999.9,
#                 "severity": "medium"
#             }]
#             data['value'] = 999.9
        
#         return data, fault_details


# class MockGPUAcceleratedGenerator:
#     """Mock GPU accelerated generator"""
#     def __init__(self, enabled=True):
#         self.enabled = enabled


# class TestEnhancedTelemetryGeneratorPro(unittest.TestCase):
#     """Test main EnhancedTelemetryGeneratorPro class"""

#     def setUp(self):
#         """Set up test fixtures"""
#         self.test_schema = {
#             "name": "test_schema",
#             "version": "1.0",
#             "fields": [
#                 {"name": "device_id", "type": "uint32", "bits": 32},
#                 {"name": "timestamp_ns", "type": "uint64", "bits": 64},
#                 {"name": "metric_id", "type": "uint16", "bits": 16},
#                 {"name": "value", "type": "float", "bits": 32}
#             ]
#         }
        
#         self.logger = logging.getLogger("test")
#         self.logger.setLevel(logging.WARNING)  # Reduce noise in tests
        
#         # Create temporary schema file
#         self.temp_schema_file = None
#         self.temp_dir = None

#     def tearDown(self):
#         """Clean up test fixtures"""
#         if self.temp_schema_file and os.path.exists(self.temp_schema_file):
#             os.unlink(self.temp_schema_file)
#         if self.temp_dir and os.path.exists(self.temp_dir):
#             import shutil
#             shutil.rmtree(self.temp_dir, ignore_errors=True)

#     def create_temp_schema_file(self) -> str:
#         """Create temporary schema file for testing"""
#         import tempfile
#         fd, path = tempfile.mkstemp(suffix='.json')
#         try:
#             with os.fdopen(fd, 'w') as f:
#                 json.dump(self.test_schema, f)
#         except Exception:
#             os.close(fd)
#             raise
#         self.temp_schema_file = path
#         return path

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_initialization_with_schema_dict(self):
#         """Test initialization with schema dictionary"""
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             logger=self.logger
#         )
        
#         self.assertEqual(generator.schema, self.test_schema)
#         self.assertEqual(generator.default_record_type, RecordType.UPDATE)
#         self.assertFalse(generator.fault_enabled)
#         self.assertIsNone(generator.fault_injector)
#         self.assertEqual(generator._next_seq_id, 1)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_initialization_with_schema_file(self):
#         """Test initialization with schema file"""
#         schema_file = self.create_temp_schema_file()
        
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_file=schema_file,
#             logger=self.logger
#         )
        
#         self.assertEqual(generator.schema, self.test_schema)

#     def test_initialization_without_schema(self):
#         """Test initialization failure without schema"""
#         with self.assertRaises(ValueError):
#             EnhancedTelemetryGeneratorPro(logger=self.logger)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker) 
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.FaultAwareRecordDataPopulator', MockFaultAwareRecordDataPopulator)
#     @patch('telemetry_generator.FaultInjector')
#     def test_initialization_with_fault_injection(self, mock_fault_injector):
#         """Test initialization with fault injection enabled"""
#         mock_injector_instance = Mock()
#         mock_fault_injector.return_value = mock_injector_instance
        
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             enable_fault_injection=True,
#             fault_rate=0.1,
#             logger=self.logger
#         )
        
#         self.assertTrue(generator.fault_enabled)
#         self.assertIsNotNone(generator.fault_injector)
#         mock_fault_injector.assert_called_once()

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_load_invalid_schema_file(self):
#         """Test loading invalid schema file"""
#         # Create invalid JSON file
#         fd, path = tempfile.mkstemp(suffix='.json')
#         try:
#             with os.fdopen(fd, 'w') as f:
#                 f.write("invalid json content {")
#         except Exception:
#             os.close(fd)
#             raise
        
#         self.temp_schema_file = path
        
#         with self.assertRaises(ValueError):
#             EnhancedTelemetryGeneratorPro(
#                 schema_file=path,
#                 logger=self.logger
#             )

#     def test_load_nonexistent_schema_file(self):
#         """Test loading non-existent schema file"""
#         with self.assertRaises(FileNotFoundError):
#             EnhancedTelemetryGeneratorPro(
#                 schema_file="non_existent_file.json",
#                 logger=self.logger
#             )

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_generate_clean_record(self):
#         """Test generating clean record without faults"""
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             logger=self.logger
#         )
        
#         record = generator.generate_clean_record()
        
#         self.assertIsInstance(record, TelemetryRecord)
#         self.assertEqual(record.record_type, RecordType.UPDATE)
#         self.assertEqual(record.sequence_id, 1)
#         self.assertIsNotNone(record.timestamp)
#         self.assertIsNotNone(record.data)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.FaultAwareRecordDataPopulator', MockFaultAwareRecordDataPopulator)
#     @patch('telemetry_generator.FaultInjector')
#     def test_generate_enhanced_record_with_faults(self, mock_fault_injector):
#         """Test generating enhanced record with faults"""
#         mock_injector_instance = Mock()
#         mock_fault_injector.return_value = mock_injector_instance
        
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             enable_fault_injection=True,
#             fault_rate=1.0,  # Always inject faults for testing
#             logger=self.logger
#         )
        
#         record, fault_details = generator.generate_enhanced_record(inject_faults=True)
        
#         self.assertIsInstance(record, TelemetryRecord)
#         self.assertIsInstance(fault_details, list)
#         if fault_details:  # If faults were injected
#             self.assertGreater(len(fault_details), 0)
#             self.assertEqual(fault_details[0]["fault_type"], "out_of_range")

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.FaultAwareRecordDataPopulator', MockFaultAwareRecordDataPopulator)
#     @patch('telemetry_generator.FaultInjector')
#     def test_generate_faulty_record(self, mock_fault_injector):
#         """Test generating faulty record (forced)"""
#         mock_injector_instance = Mock()
#         mock_fault_injector.return_value = mock_injector_instance
        
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             enable_fault_injection=True,
#             logger=self.logger
#         )
        
#         record, fault_details = generator.generate_faulty_record()
        
#         self.assertIsInstance(record, TelemetryRecord)
#         self.assertIsInstance(fault_details, list)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_generate_faulty_record_without_fault_injection(self):
#         """Test generating faulty record when fault injection is disabled"""
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             enable_fault_injection=False,
#             logger=self.logger
#         )
        
#         record, fault_details = generator.generate_faulty_record()
        
#         self.assertIsInstance(record, TelemetryRecord)
#         self.assertEqual(fault_details, [])

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_pack_record_enhanced(self):
#         """Test packing record to binary format"""
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             logger=self.logger
#         )
        
#         record = generator.generate_clean_record()
#         packed_data = generator.pack_record_enhanced(record)
        
#         self.assertEqual(packed_data, b"packed_binary_data")

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_format_json(self):
#         """Test formatting record as JSON"""
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             logger=self.logger
#         )
        
#         record = generator.generate_clean_record()
#         json_output = generator.format_json(record)
        
#         self.assertIsInstance(json_output, str)
#         self.assertIn("json_formatted", json_output)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_format_ndjson(self):
#         """Test formatting record as NDJSON"""
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             logger=self.logger
#         )
        
#         record = generator.generate_clean_record()
#         ndjson_output = generator.format_ndjson(record)
        
#         self.assertIsInstance(ndjson_output, str)
#         self.assertIn("ndjson_formatted", ndjson_output)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_format_influx_line(self):
#         """Test formatting record as InfluxDB line protocol"""
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             logger=self.logger
#         )
        
#         record = generator.generate_clean_record()
#         influx_output = generator.format_influx_line(record, "telemetry")
        
#         self.assertIsInstance(influx_output, str)
#         self.assertIn("telemetry,device_id=123", influx_output)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.FaultAwareRecordDataPopulator', MockFaultAwareRecordDataPopulator)
#     @patch('telemetry_generator.FaultInjector')
#     def test_generate_batch_with_faults(self, mock_fault_injector):
#         """Test generating batch of records with faults"""
#         mock_injector_instance = Mock()
#         mock_fault_injector.return_value = mock_injector_instance
        
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             enable_fault_injection=True,
#             logger=self.logger
#         )
        
#         records, all_fault_details = generator.generate_batch_with_faults(
#             batch_size=5,
#             fault_ratio=0.5
#         )
        
#         self.assertEqual(len(records), 5)
#         self.assertIsInstance(all_fault_details, list)
        
#         # Check that all records are TelemetryRecord instances
#         for record in records:
#             self.assertIsInstance(record, TelemetryRecord)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.FaultInjector')
#     def test_get_fault_statistics(self, mock_fault_injector):
#         """Test getting fault statistics"""
#         mock_injector_instance = Mock()
#         mock_stats = {
#             "total_records": 100,
#             "faulty_records": 5,
#             "fault_rate_percent": 5.0
#         }
#         mock_injector_instance.get_statistics.return_value = mock_stats
#         mock_fault_injector.return_value = mock_injector_instance
        
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             enable_fault_injection=True,
#             logger=self.logger
#         )
        
#         stats = generator.get_fault_statistics()
        
#         self.assertEqual(stats, mock_stats)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_get_fault_statistics_no_injection(self):
#         """Test getting fault statistics when fault injection is disabled"""
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             enable_fault_injection=False,
#             logger=self.logger
#         )
        
#         stats = generator.get_fault_statistics()
        
#         self.assertIsNone(stats)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.FaultInjector')
#     def test_reset_fault_statistics(self, mock_fault_injector):
#         """Test resetting fault statistics"""
#         mock_injector_instance = Mock()
#         mock_fault_injector.return_value = mock_injector_instance
        
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             enable_fault_injection=True,
#             logger=self.logger
#         )
        
#         generator.reset_fault_statistics()
        
#         mock_injector_instance.reset_statistics.assert_called_once()

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.FaultAwareRecordDataPopulator', MockFaultAwareRecordDataPopulator)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     @patch('telemetry_generator.FaultInjector')
#     def test_configure_fault_injection_enable(self, mock_fault_injector):
#         """Test dynamically enabling fault injection"""
#         mock_injector_instance = Mock()
#         mock_fault_injector.return_value = mock_injector_instance
        
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             enable_fault_injection=False,
#             logger=self.logger
#         )
        
#         # Initially disabled
#         self.assertFalse(generator.fault_enabled)
        
#         # Enable fault injection
#         generator.configure_fault_injection(enable=True, fault_rate=0.1)
        
#         self.assertTrue(generator.fault_enabled)
#         self.assertIsNotNone(generator.fault_injector)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_configure_fault_injection_disable(self):
#         """Test dynamically disabling fault injection"""
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             enable_fault_injection=False,
#             logger=self.logger
#         )
        
#         # Disable fault injection
#         generator.configure_fault_injection(enable=False)
        
#         self.assertFalse(generator.fault_enabled)
#         self.assertIsNone(generator.fault_injector)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.FaultInjector')
#     def test_save_fault_config(self, mock_fault_injector):
#         """Test saving fault configuration to file"""
#         mock_injector_instance = Mock()
#         mock_fault_injector.return_value = mock_injector_instance
        
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             enable_fault_injection=True,
#             logger=self.logger
#         )
        
#         config_file = "test_config.json"
#         generator.save_fault_config(config_file)
        
#         mock_injector_instance.save_config_to_file.assert_called_once_with(config_file)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_save_fault_config_no_injection(self):
#         """Test saving fault configuration when fault injection is disabled"""
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             enable_fault_injection=False,
#             logger=self.logger
#         )
        
#         with self.assertRaises(ValueError):
#             generator.save_fault_config("test_config.json")

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_sequential_id_generation(self):
#         """Test sequential ID generation"""
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             add_sequential_id=True,
#             logger=self.logger
#         )
        
#         record1 = generator.generate_clean_record()
#         record2 = generator.generate_clean_record()
#         record3 = generator.generate_clean_record()
        
#         self.assertEqual(record1.sequence_id, 1)
#         self.assertEqual(record2.sequence_id, 2)
#         self.assertEqual(record3.sequence_id, 3)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_context_manager(self):
#         """Test context manager functionality"""
#         with EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             logger=self.logger
#         ) as generator:
#             self.assertIsInstance(generator, EnhancedTelemetryGeneratorPro)
#             record = generator.generate_clean_record()
#             self.assertIsInstance(record, TelemetryRecord)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_string_representation(self):
#         """Test string representation"""
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             logger=self.logger
#         )
        
#         repr_str = repr(generator)
#         self.assertIn("EnhancedTelemetryGeneratorPro", repr_str)
#         self.assertIn("test_schema", repr_str)


# class TestErrorHandling(unittest.TestCase):
#     """Test error handling in various scenarios"""

#     def setUp(self):
#         self.test_schema = {
#             "name": "test_schema",
#             "version": "1.0",
#             "fields": []
#         }
#         self.logger = logging.getLogger("test")
#         self.logger.setLevel(logging.CRITICAL)  # Suppress error logs in tests

#     @patch('telemetry_generator.BinarySchemaProcessor', side_effect=Exception("Schema error"))
#     def test_schema_processor_initialization_error(self, mock_schema_processor):
#         """Test handling of schema processor initialization error"""
#         with self.assertRaises(Exception):
#             EnhancedTelemetryGeneratorPro(
#                 schema_dict=self.test_schema,
#                 logger=self.logger
#             )

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', side_effect=Exception("Populator error"))
#     def test_data_populator_initialization_error(self, mock_populator):
#         """Test handling of data populator initialization error"""
#         with self.assertRaises(Exception):
#             EnhancedTelemetryGeneratorPro(
#                 schema_dict=self.test_schema,
#                 logger=self.logger
#             )

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     def test_gpu_initialization_error(self):
#         """Test handling of GPU initialization error"""
#         with patch('telemetry_generator.GPUAcceleratedGenerator', side_effect=Exception("GPU error")):
#             generator = EnhancedTelemetryGeneratorPro(
#                 schema_dict=self.test_schema,
#                 enable_gpu=True,
#                 logger=self.logger
#             )
#             # Should continue without GPU support
#             self.assertIsNone(generator.gpu_generator)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_fault_injection_setup_error(self):
#         """Test handling of fault injection setup error"""
#         with patch('telemetry_generator.FaultInjector', side_effect=Exception("Fault injector error")):
#             generator = EnhancedTelemetryGeneratorPro(
#                 schema_dict=self.test_schema,
#                 enable_fault_injection=True,
#                 logger=self.logger
#             )
#             # Should continue without fault injection
#             self.assertFalse(generator.fault_enabled)
#             self.assertIsNone(generator.fault_injector)


# class TestAdvancedFunctionality(unittest.TestCase):
#     """Test advanced functionality and edge cases"""

#     def setUp(self):
#         self.test_schema = {
#             "name": "test_schema",
#             "version": "1.0",
#             "fields": [
#                 {"name": "device_id", "type": "uint32", "bits": 32},
#                 {"name": "timestamp_ns", "type": "uint64", "bits": 64},
#                 {"name": "metric_id", "type": "uint16", "bits": 16},
#                 {"name": "value", "type": "float", "bits": 32}
#             ]
#         }
#         self.logger = logging.getLogger("test")
#         self.logger.setLevel(logging.WARNING)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_gpu_acceleration_disabled(self):
#         """Test behavior when GPU is disabled"""
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             enable_gpu=False,
#             logger=self.logger
#         )
        
#         self.assertIsNone(generator.gpu_generator)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_types_file_detection(self):
#         """Test automatic types file detection"""
#         # Create temporary directory structure
#         import tempfile
#         with tempfile.TemporaryDirectory() as temp_dir:
#             # Create schema file
#             schema_file = os.path.join(temp_dir, "schema.json")
#             with open(schema_file, 'w') as f:
#                 json.dump(self.test_schema, f)
            
#             # Create types file in same directory
#             types_file = os.path.join(temp_dir, "types.json")
#             with open(types_file, 'w') as f:
#                 json.dump({"types": []}, f)
            
#             generator = EnhancedTelemetryGeneratorPro(
#                 schema_file=schema_file,
#                 logger=self.logger
#             )
            
#             self.assertEqual(generator.types_file, types_file)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_custom_record_type(self):
#         """Test generation with custom record type"""
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             default_record_type=RecordType.HEARTBEAT,
#             logger=self.logger
#         )
        
#         record = generator.generate_clean_record()
#         self.assertEqual(record.record_type, RecordType.HEARTBEAT)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_custom_output_directory(self):
#         """Test custom output directory setting"""
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             output_dir="/custom/output/dir",
#             logger=self.logger
#         )
        
#         self.assertEqual(generator.output_dir, "/custom/output/dir")

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.FaultInjector')
#     def test_fault_config_file_loading(self, mock_fault_injector):
#         """Test loading fault configuration from file"""
#         mock_injector_instance = Mock()
#         mock_fault_injector.return_value = mock_injector_instance
        
#         # Create temporary config file
#         import tempfile
#         with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
#             config_data = {
#                 "global_fault_rate": 0.1,
#                 "fault_configs": []
#             }
#             json.dump(config_data, f)
#             temp_config_file = f.name
        
#         try:
#             generator = EnhancedTelemetryGeneratorPro(
#                 schema_dict=self.test_schema,
#                 enable_fault_injection=True,
#                 fault_config_file=temp_config_file,
#                 logger=self.logger
#             )
            
#             # Should have called load_config_from_file
#             mock_injector_instance.load_config_from_file.assert_called_once_with(temp_config_file)
#         finally:
#             os.unlink(temp_config_file)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.FaultInjector')
#     def test_fault_types_configuration(self, mock_fault_injector):
#         """Test configuration with specific fault types"""
#         mock_fault_injector.return_value = Mock()
        
#         fault_types = ["out_of_range", "wrong_type", "null_values"]
        
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             enable_fault_injection=True,
#             fault_types=fault_types,
#             logger=self.logger
#         )
        
#         # Should have created FaultInjector with custom configs
#         mock_fault_injector.assert_called_once()

#     @patch('telemetry_generator.TelemetryUtilities')
#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_get_enhanced_schema_info(self, mock_utilities_class):
#         """Test getting enhanced schema information"""
#         mock_utilities_instance = Mock()
#         mock_schema_info = {
#             "name": "test_schema",
#             "fields": 4,
#             "total_bits": 256
#         }
#         mock_utilities_instance.get_schema_info.return_value = mock_schema_info
#         mock_utilities_class.return_value = mock_utilities_instance
        
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             logger=self.logger
#         )
        
#         schema_info = generator.get_enhanced_schema_info()
        
#         self.assertEqual(schema_info, mock_schema_info)
#         mock_utilities_class.assert_called_once()

#     @patch('telemetry_generator.TelemetryUtilities', side_effect=Exception("Utilities error"))
#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_get_enhanced_schema_info_error(self, mock_utilities_class):
#         """Test getting schema info with error"""
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             logger=self.logger
#         )
        
#         schema_info = generator.get_enhanced_schema_info()
        
#         self.assertEqual(schema_info, {})

#     @patch('telemetry_generator.TelemetryUtilities')
#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_estimate_storage_requirements(self, mock_utilities_class):
#         """Test storage requirements estimation"""
#         mock_utilities_instance = Mock()
#         mock_storage_info = {
#             "total_size_bytes": 1000000,
#             "per_record_bytes": 100,
#             "compression_ratio": 0.7
#         }
#         mock_utilities_instance.estimate_storage_requirements.return_value = mock_storage_info
#         mock_utilities_class.return_value = mock_utilities_instance
        
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             logger=self.logger
#         )
        
#         storage_info = generator.estimate_storage_requirements(10000, OutputFormat.BINARY, 0.7)
        
#         self.assertEqual(storage_info, mock_storage_info)
#         mock_utilities_instance.estimate_storage_requirements.assert_called_once_with(
#             10000, OutputFormat.BINARY, 0.7
#         )

#     @patch('telemetry_generator.BenchmarkRunner')
#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_benchmark_generation_speed(self, mock_benchmark_class):
#         """Test benchmarking generation speed"""
#         mock_benchmark_instance = Mock()
#         mock_benchmark_results = {
#             "regular_records_per_sec": 10000,
#             "batch_records_per_sec": 50000,
#             "average_time_per_record_ms": 0.1
#         }
#         mock_benchmark_instance.benchmark_generation_speed.return_value = mock_benchmark_results
#         mock_benchmark_class.return_value = mock_benchmark_instance
        
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             logger=self.logger
#         )
        
#         results = generator.benchmark_generation_speed(test_records=1000)
        
#         # Should have clean results
#         self.assertIn("clean_regular_records_per_sec", results)
#         mock_benchmark_instance.benchmark_generation_speed.assert_called()

#     @patch('telemetry_generator.TelemetryFileWriter')
#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_write_records_enhanced(self, mock_file_writer_class):
#         """Test writing enhanced records"""
#         mock_writer_instance = Mock()
#         mock_file_writer_class.return_value = mock_writer_instance
        
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             logger=self.logger
#         )
        
#         generator.write_records_enhanced("test.bin", 1000)
        
#         mock_writer_instance.write_records_enhanced.assert_called_once()

#     @patch('telemetry_generator.GPUBatchGenerator')
#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_generate_batch_gpu_accelerated(self, mock_gpu_batch_class):
#         """Test GPU accelerated batch generation"""
#         mock_gpu_batch_instance = Mock()
#         mock_records = [Mock(spec=TelemetryRecord) for _ in range(5)]
#         mock_gpu_batch_instance.generate_batch_gpu_accelerated.return_value = mock_records
#         mock_gpu_batch_class.return_value = mock_gpu_batch_instance
        
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             enable_gpu=True,
#             logger=self.logger
#         )
#         generator.gpu_generator = MockGPUAcceleratedGenerator()
        
#         records = generator.generate_batch_gpu_accelerated(5)
        
#         self.assertEqual(len(records), 5)
#         self.assertEqual(generator._next_seq_id, 6)  # Should increment by batch_size

#     @patch('telemetry_generator.TelemetryFileWriter')
#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_generate_multiple_files_enhanced(self, mock_file_writer_class):
#         """Test generating multiple enhanced files"""
#         mock_writer_instance = Mock()
#         mock_file_writer_class.return_value = mock_writer_instance
#         mock_file_list = ["file1.bin", "file2.bin", "file3.bin"]
#         mock_writer_instance.generate_multiple_files_enhanced.return_value = mock_file_list
        
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             logger=self.logger
#         )
        
#         files = generator.generate_multiple_files_enhanced(num_files=3)
        
#         self.assertEqual(files, mock_file_list)
#         mock_writer_instance.generate_multiple_files_enhanced.assert_called_once()

#     @patch('telemetry_generator.TelemetryFileWriter')
#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_generate_multiple_files_enhanced_async(self, mock_file_writer_class):
#         """Test async generation of multiple enhanced files"""
#         async def test_async():
#             mock_writer_instance = Mock()
#             mock_file_writer_class.return_value = mock_writer_instance
#             mock_file_list = ["file1.bin", "file2.bin", "file3.bin"]
            
#             # Mock async method
#             async def mock_async_generate(*args, **kwargs):
#                 return mock_file_list
#             mock_writer_instance.generate_multiple_files_enhanced_async = mock_async_generate
            
#             generator = EnhancedTelemetryGeneratorPro(
#                 schema_dict=self.test_schema,
#                 logger=self.logger
#             )
            
#             files = await generator.generate_multiple_files_enhanced_async(num_files=3)
            
#             self.assertEqual(files, mock_file_list)
        
#         # Run the async test
#         asyncio.run(test_async())

#     @patch('telemetry_generator.FactoryMethods')
#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_from_cli_params(self, mock_factory_methods):
#         """Test factory method for CLI parameters"""
#         mock_generator = Mock()
#         mock_factory_methods.from_cli_params.return_value = mock_generator
        
#         result = EnhancedTelemetryGeneratorPro.from_cli_params(
#             "schema.json", 
#             "types.json",
#             logger=self.logger
#         )
        
#         self.assertEqual(result, mock_generator)
#         mock_factory_methods.from_cli_params.assert_called_once()


# class TestDataPopulatorIntegration(unittest.TestCase):
#     """Test integration with different data populators"""

#     def setUp(self):
#         self.test_schema = {
#             "name": "test_schema",
#             "version": "1.0", 
#             "fields": []
#         }
#         self.logger = logging.getLogger("test")
#         self.logger.setLevel(logging.CRITICAL)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_regular_data_populator(self):
#         """Test with regular data populator (no faults)"""
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             enable_fault_injection=False,
#             logger=self.logger
#         )
        
#         self.assertIsInstance(generator.data_populator, MockRecordDataPopulator)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.FaultAwareRecordDataPopulator', MockFaultAwareRecordDataPopulator)
#     @patch('telemetry_generator.FaultInjector')
#     def test_fault_aware_data_populator(self, mock_fault_injector):
#         """Test with fault-aware data populator"""
#         mock_fault_injector.return_value = Mock()
        
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             enable_fault_injection=True,
#             logger=self.logger
#         )
        
#         self.assertIsInstance(generator.data_populator, MockFaultAwareRecordDataPopulator)

#     @patch('telemetry_generator.BinarySchemaProcessor', MockBinarySchemaProcessor)
#     @patch('telemetry_generator.BinaryRecordPacker', MockBinaryRecordPacker)
#     @patch('telemetry_generator.OutputFormatter', MockOutputFormatter)
#     @patch('telemetry_generator.RecordDataPopulator', MockRecordDataPopulator)
#     def test_data_populator_error_handling(self):
#         """Test error handling in data populator"""
#         generator = EnhancedTelemetryGeneratorPro(
#             schema_dict=self.test_schema,
#             logger=self.logger
#         )
        
#         # Mock data populator to raise exception
#         generator.data_populator.populate_record_data = Mock(
#             side_effect=Exception("Populator error")
#         )
        
#         with self.assertRaises(Exception):
#             generator.generate_clean_record()


# if __name__ == '__main__':
#     # Configure logging for tests
#     logging.basicConfig(level=logging.CRITICAL)
    
#     # Create test suite
#     test_suite = unittest.TestSuite()
    
#     # Add all test classes
#     test_classes = [
#         TestEnhancedTelemetryGeneratorPro,
#         TestErrorHandling,
#         TestAdvancedFunctionality,
#         TestDataPopulatorIntegration
#     ]
    
#     for test_class in test_classes:
#         tests = unittest.TestLoader().loadTestsFromTestCase(test_class)
#         test_suite.addTests(tests)
    
#     # Run tests
#     runner = unittest.TextTestRunner(verbosity=2)
#     result = runner.run(test_suite)
    
#     # Print summary
#     print(f"\nTests run: {result.testsRun}")
#     print(f"Failures: {len(result.failures)}")
#     print(f"Errors: {len(result.errors)}")
    
#     if result.failures:
#         print("\nFailures:")
#         for test, traceback in result.failures:
#             print(f"- {test}: {traceback}")
    
#     if result.errors:
#         print("\nErrors:")  
#         for test, traceback in result.errors:
#             print(f"- {test}: {traceback}")


# test_telemetry_generator_full.py
import unittest
from unittest import mock
from unittest.mock import MagicMock, patch, AsyncMock
import asyncio
from telemetry_generator.telemetry_generator import EnhancedTelemetryGeneratorPro
from telemetry_generator.types_and_enums import RecordType, TelemetryRecord

class TestEnhancedTelemetryGeneratorProFull(unittest.TestCase):

    def setUp(self):
        self.mock_schema = {
            "schema_name": "test_schema",
            "total_bits": 64,
            "fields": [{"name": "field1", "bits": 32}, {"name": "field2", "bits": 32}]
        }

        # Patch dependencies
        self.patcher_schema = patch('telemetry_generator.telemetry_generator.BinarySchemaProcessor')
        self.MockSchemaProcessor = self.patcher_schema.start()
        self.addCleanup(self.patcher_schema.stop)

        self.patcher_packer = patch('telemetry_generator.telemetry_generator.BinaryRecordPacker')
        self.MockRecordPacker = self.patcher_packer.start()
        self.addCleanup(self.patcher_packer.stop)

        self.patcher_formatter = patch('telemetry_generator.telemetry_generator.OutputFormatter')
        self.MockFormatter = self.patcher_formatter.start()
        self.addCleanup(self.patcher_formatter.stop)

        self.patcher_fault = patch('telemetry_generator.telemetry_generator.FaultInjector')
        self.MockFaultInjector = self.patcher_fault.start()
        self.addCleanup(self.patcher_fault.stop)

        # Mock data_populator
        self.mock_data_populator = MagicMock()
        self.mock_data_populator.populate_record_data.return_value = {"field1": 1, "field2": 2}

    def _create_gen(self, fault_enabled=False):
        gen = EnhancedTelemetryGeneratorPro(schema_dict=self.mock_schema, enable_fault_injection=fault_enabled)
        gen.data_populator = self.mock_data_populator
        return gen

    def test_generate_enhanced_record_clean(self):
        gen = self._create_gen()
        record, faults = gen.generate_enhanced_record()
        self.assertIsInstance(record, TelemetryRecord)
        self.assertEqual(faults, [])

    def test_generate_clean_record(self):
        gen = self._create_gen()
        record = gen.generate_clean_record()
        self.assertIsInstance(record, TelemetryRecord)

    def test_generate_faulty_record_with_fault_injection(self):
        gen = self._create_gen(fault_enabled=True)
        record, faults = gen.generate_faulty_record()
        self.assertIsInstance(record, TelemetryRecord)
        self.assertEqual(faults, [])

    def test_pack_record_enhanced_calls_packer(self):
        gen = self._create_gen()
        gen.record_packer.pack_record = MagicMock(return_value=b'binarydata')
        record, _ = gen.generate_enhanced_record()
        packed = gen.pack_record_enhanced(record)
        self.assertEqual(packed, b'binarydata')
        gen.record_packer.pack_record.assert_called_once_with(record.data)

    def test_format_json_ndjson_influx(self):
        gen = self._create_gen()
        record, _ = gen.generate_enhanced_record()
        gen.formatter.format_json.return_value = '{"field1":1}'
        gen.formatter.format_ndjson.return_value = '{"field1":1}'
        gen.formatter.format_influx_line.return_value = 'telemetry field1=1'
        self.assertEqual(gen.format_json(record), '{"field1":1}')
        self.assertEqual(gen.format_ndjson(record), '{"field1":1}')
        self.assertEqual(gen.format_influx_line(record), 'telemetry field1=1')

    def test_get_enhanced_schema_info(self):
        gen = self._create_gen()
        with patch('telemetry_generator.utilities.TelemetryUtilities') as MockUtils:
            util_instance = MockUtils.return_value
            util_instance.get_schema_info.return_value = {"fields": 2}
            info = gen.get_enhanced_schema_info()
            self.assertEqual(info, {"fields": 2})

    def test_get_and_reset_fault_statistics(self):
        gen = self._create_gen(fault_enabled=True)
        gen.fault_injector.get_statistics = MagicMock(return_value={"faults": 5})
        stats = gen.get_fault_statistics()
        self.assertEqual(stats, {"faults": 5})
        gen.fault_injector.reset_statistics = MagicMock()
        gen.reset_fault_statistics()
        gen.fault_injector.reset_statistics.assert_called_once()

    def test_configure_fault_injection_enable_disable(self):
        gen = self._create_gen()
        gen.configure_fault_injection(enable=False)
        self.assertFalse(gen.fault_enabled)
        gen.configure_fault_injection(enable=True, fault_types=['type1'])
        self.assertTrue(gen.fault_enabled)

    def test_save_fault_config(self):
        gen = self._create_gen(fault_enabled=True)
        gen.fault_injector.save_config_to_file = MagicMock()
        gen.save_fault_config("dummy.json")
        gen.fault_injector.save_config_to_file.assert_called_once_with("dummy.json")

    def test_generate_batch_with_faults(self):
        gen = self._create_gen()
        records, faults = gen.generate_batch_with_faults(batch_size=3)
        self.assertEqual(len(records), 3)
        self.assertEqual(faults, [])

    def test_write_records_enhanced_calls_writer(self):
        gen = self._create_gen()
        with patch('telemetry_generator.file_writer.TelemetryFileWriter') as MockWriter:
            mock_writer_instance = MockWriter.return_value
            mock_writer_instance.write_records_enhanced.return_value = "success"
            result = gen.write_records_enhanced("dummy_path", 5)
            self.assertEqual(result, "success")

    def test_generate_multiple_files_enhanced_calls_writer(self):
        gen = self._create_gen()
        with patch('telemetry_generator.file_writer.TelemetryFileWriter') as MockWriter:
            mock_writer_instance = MockWriter.return_value
            mock_writer_instance.generate_multiple_files_enhanced.return_value = ["file1", "file2"]
            result = gen.generate_multiple_files_enhanced()
            self.assertEqual(result, ["file1", "file2"])

    def test_generate_multiple_files_enhanced_async(self):
        gen = self._create_gen()
        with patch('telemetry_generator.file_writer.TelemetryFileWriter') as MockWriter:
            mock_writer_instance = MockWriter.return_value
            mock_writer_instance.generate_multiple_files_enhanced_async = AsyncMock(return_value=["async_file1"])
            loop = asyncio.get_event_loop()
            result = loop.run_until_complete(gen.generate_multiple_files_enhanced_async())
            self.assertEqual(result, ["async_file1"])

    def test_generate_batch_gpu_accelerated(self):
        gen = self._create_gen()
        with patch('telemetry_generator.gpu_batch_generator.GPUBatchGenerator') as MockBatchGen:
            mock_instance = MockBatchGen.return_value
            mock_instance.generate_batch_gpu_accelerated.return_value = [
                TelemetryRecord(
                    record_type=RecordType.UPDATE,
                    timestamp=1,
                    sequence_id=1,
                    data={"field1": 123}  # ← חייב להכיל לפחות שדה אחד
                )
            ]            
            gen.gpu_generator = MagicMock()
            records = gen.generate_batch_gpu_accelerated(batch_size=1)
            self.assertEqual(len(records), 1)

    def test_estimate_storage_requirements_returns_dict(self):
        gen = self._create_gen()
        with patch('telemetry_generator.utilities.TelemetryUtilities') as MockUtils:
            util_instance = MockUtils.return_value
            util_instance.estimate_storage_requirements.return_value = {"estimated_bytes": 128}
            result = gen.estimate_storage_requirements(10)
            self.assertEqual(result, {"estimated_bytes": 128})

    def test_benchmark_generation_speed_returns_dict(self):
        gen = self._create_gen()
        with patch('telemetry_generator.utilities.BenchmarkRunner') as MockBenchmark:
            benchmark_instance = MockBenchmark.return_value
            benchmark_instance.benchmark_generation_speed.return_value = {"records_per_sec": 1000}
            result = gen.benchmark_generation_speed(test_records=10)
            self.assertIsInstance(result, dict)

    def test_context_manager(self):
        gen = self._create_gen()
        with gen as g:
            self.assertIs(g, gen)
        # test __repr__ fallback
        repr_str = repr(gen)
        self.assertIn("EnhancedTelemetryGeneratorPro", repr_str)

if __name__ == "__main__":
    unittest.main()
