"""
test_telemetry_generator.py
Comprehensive test suite for EnhancedTelemetryGeneratorPro
"""

import unittest
import tempfile
import os
import json
import logging
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any, List

# Import the modules to test
from telemetry_generator import EnhancedTelemetryGeneratorPro
from telemetry_generator.types_and_enums import RecordType, OutputFormat, TelemetryRecord
from telemetry_generator.fault_injector import FaultType, FaultConfig


class TestEnhancedTelemetryGeneratorPro(unittest.TestCase):
    """Test suite for EnhancedTelemetryGeneratorPro"""
    def setUp(self):
        """Set up test fixtures before each test method"""
        self.test_schema = {
            "schema_name": "test_schema",
            "version": "1.0",
            "endianness": "little",
            "fields": [
                {"name": "seq_no", "type": "uint32", "bits": 32, "start_bit": 0, "end_bit": 31, "desc": "Sequence number"},
                {"name": "timestamp_ns", "type": "uint64", "bits": 64, "start_bit": 32, "end_bit": 95, "desc": "Timestamp in nanoseconds"},
                {"name": "device_id", "type": "uint16", "bits": 16, "start_bit": 96, "end_bit": 111, "desc": "Device identifier"}
            ]
        }
        # Temporary directory and files
        self.temp_dir = tempfile.mkdtemp()
        self.schema_file = os.path.join(self.temp_dir, "test_schema.json")
        self.types_file = os.path.join(self.temp_dir, "types.json")
        self.fault_config_file = os.path.join(self.temp_dir, "fault_config.json")

        # Write files
        with open(self.schema_file, 'w') as f:
            json.dump(self.test_schema, f)

        test_types = {"uint8": "np.uint8", "int8": "np.int8", "uint16": "np.uint16", "uint32": "np.uint32", "uint64": "np.uint64", "bytes": "np.bytes_"}
        with open(self.types_file, 'w') as f:
            json.dump(test_types, f)

        fault_config = {"global_fault_rate": 0.1, "fault_configs": [{"fault_type": "out_of_range","probability": 0.05,"severity": "medium","field_patterns": ["*_id"],"exclude_fields": [],"parameters": {"multiplier_range": [2,5]}}]}
        with open(self.fault_config_file, 'w') as f:
            json.dump(fault_config, f)

        self.logger = logging.getLogger('test_logger')
        self.logger.setLevel(logging.DEBUG)

    # def setUp(self):
    #     """Set up test fixtures before each test method"""
    #     # Create a sample schema for testing
    #     self.test_schema = {
    #         "schema_name": "test_schema",
    #         "version": "1.0",
    #         "endianness": "little",
    #         "fields": [
    #             {
    #                 "name": "seq_no",
    #                 "type": "uint32",
    #                 "bits": 32,
    #                 "start_bit": 0,
    #                 "end_bit": 31,
    #                 "desc": "Sequence number"
    #             },
    #             {
    #                 "name": "timestamp_ns",
    #                 "type": "uint64",
    #                 "bits": 64,
    #                 "start_bit": 32,
    #                 "end_bit": 95,
    #                 "desc": "Timestamp in nanoseconds"
    #             },
    #             {
    #                 "name": "device_id",
    #                 "type": "uint16",
    #                 "bits": 16,
    #                 "start_bit": 96,
    #                 "end_bit": 111,
    #                 "desc": "Device identifier"
    #             }
    #         ]
    #     }
        
    #     # Create temporary files for testing
    #     self.temp_dir = tempfile.mkdtemp()
    #     self.schema_file = os.path.join(self.temp_dir, "test_schema.json")
    #     self.types_file = os.path.join(self.temp_dir, "types.json")
    #     self.fault_config_file = os.path.join(self.temp_dir, "fault_config.json")
        
    #     # Write test schema to file
    #     with open(self.schema_file, 'w') as f:
    #         json.dump(self.test_schema, f)
        
    #     # Create test types file
    #     test_types = {
    #         "uint8": "np.uint8", 
    #         "int8": "np.int8", 
    #         "uint16": "np.uint16", 
    #         "uint32": "np.uint32",
    #         "uint64": "np.uint64",
    #         "bytes": "np.bytes_"
    #     }
    #     with open(self.types_file, 'w') as f:
    #         json.dump(test_types, f)
        
    #     # Create test fault config
    #     fault_config = {
    #         "global_fault_rate": 0.1,
    #         "fault_configs": [
    #             {
    #                 "fault_type": "out_of_range",
    #                 "probability": 0.05,
    #                 "severity": "medium",
    #                 "field_patterns": ["*_id"],
    #                 "exclude_fields": [],
    #                 "parameters": {"multiplier_range": [2, 5]}
    #             }
    #         ]
    #     }
    #     with open(self.fault_config_file, 'w') as f:
    #         json.dump(fault_config, f)
        
    #     # Set up logging
    #     self.logger = logging.getLogger('test_logger')
    #     self.logger.setLevel(logging.DEBUG)

    def tearDown(self):
        """Clean up temporary files"""
        try:
            os.unlink(self.schema_file)
            os.unlink(self.types_file)
            os.unlink(self.fault_config_file)
            os.rmdir(self.temp_dir)
        except OSError:
            pass

    def test_initialization_with_schema_file(self):
        """Test initialization using schema file loaded as dict"""
        try:
            with open(self.schema_file, 'r') as f:
                schema_dict = json.load(f)

            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=schema_dict,
                types_file=self.types_file,
                logger=self.logger
            )

            self.assertIsNotNone(generator.schema_processor)
            self.assertIsNotNone(generator.record_packer)
            self.assertIsNotNone(generator.formatter)
            self.assertIsNotNone(generator.data_populator)
            self.assertEqual(generator.default_record_type, RecordType.UPDATE)
            self.assertFalse(generator.fault_enabled)

        except Exception as e:
            self.fail(f"Initialization with schema dict from file failed: {e}")

    # The rest of the tests can stay the same, because they already use schema_dict
    def test_initialization_with_schema_dict(self):
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                logger=self.logger
            )
            self.assertIsNotNone(generator.schema_processor)
            self.assertEqual(generator.schema, self.test_schema)
        except Exception as e:
            self.fail(f"Initialization with schema dict failed: {e}")
    def test_initialization_with_fault_injection_enabled(self):
        """Test initialization with fault injection enabled"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                enable_fault_injection=True,
                fault_rate=0.1,
                logger=self.logger
            )
            
            self.assertTrue(generator.fault_enabled)
            self.assertIsNotNone(generator.fault_injector)
            
        except Exception as e:
            self.fail(f"Initialization with fault injection failed: {e}")

    def test_initialization_with_fault_config_file(self):
        """Test initialization with fault configuration file"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                enable_fault_injection=True,
                fault_config_file=self.fault_config_file,
                logger=self.logger
            )
            
            self.assertTrue(generator.fault_enabled)
            self.assertIsNotNone(generator.fault_injector)
            
        except Exception as e:
            self.fail(f"Initialization with fault config file failed: {e}")

    def test_initialization_errors(self):
        """Test initialization error handling"""
        # Test missing schema
        with self.assertRaises(ValueError):
            EnhancedTelemetryGeneratorPro(logger=self.logger)
        
        # Test non-existent schema file
        with self.assertRaises(FileNotFoundError):
            EnhancedTelemetryGeneratorPro(
                schema_file="non_existent.json",
                logger=self.logger
            )

    def test_generate_clean_record(self):
        """Test clean record generation"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                logger=self.logger
            )
            
            record = generator.generate_clean_record()
            
            self.assertIsInstance(record, TelemetryRecord)
            self.assertEqual(record.record_type, RecordType.UPDATE)
            self.assertIsInstance(record.timestamp, int)
            self.assertIsInstance(record.sequence_id, int)
            self.assertIsInstance(record.data, dict)
            self.assertGreater(len(record.data), 0)
            
        except Exception as e:
            self.fail(f"Clean record generation failed: {e}")

    def test_generate_enhanced_record(self):
        """Test enhanced record generation"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                logger=self.logger
            )
            
            record, fault_details = generator.generate_enhanced_record()
            
            self.assertIsInstance(record, TelemetryRecord)
            self.assertIsInstance(fault_details, list)
            
        except Exception as e:
            self.fail(f"Enhanced record generation failed: {e}")

    def test_generate_faulty_record(self):
        """Test faulty record generation"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                enable_fault_injection=True,
                fault_rate=1.0,  # Force faults
                logger=self.logger
            )
            
            record, fault_details = generator.generate_faulty_record()
            
            self.assertIsInstance(record, TelemetryRecord)
            self.assertIsInstance(fault_details, list)
            
        except Exception as e:
            self.fail(f"Faulty record generation failed: {e}")

    def test_generate_faulty_record_without_fault_injection(self):
        """Test faulty record generation when fault injection is disabled"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                enable_fault_injection=False,
                logger=self.logger
            )
            
            record, fault_details = generator.generate_faulty_record()
            
            self.assertIsInstance(record, TelemetryRecord)
            self.assertEqual(len(fault_details), 0)
            
        except Exception as e:
            self.fail(f"Faulty record generation without fault injection failed: {e}")

    def test_pack_record_enhanced(self):
        """Test binary record packing"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                logger=self.logger
            )
            
            record = generator.generate_clean_record()
            packed_data = generator.pack_record_enhanced(record)
            
            self.assertIsInstance(packed_data, bytes)
            self.assertGreater(len(packed_data), 0)
            
        except Exception as e:
            self.fail(f"Record packing failed: {e}")

    def test_format_json(self):
        """Test JSON formatting"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                logger=self.logger
            )
            
            record = generator.generate_clean_record()
            json_str = generator.format_json(record)
            
            self.assertIsInstance(json_str, str)
            # Validate JSON structure
            parsed = json.loads(json_str)
            self.assertIn("schema", parsed)
            self.assertIn("timestamp", parsed)
            
        except Exception as e:
            self.fail(f"JSON formatting failed: {e}")

    def test_format_ndjson(self):
        """Test NDJSON formatting"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                logger=self.logger
            )
            
            record = generator.generate_clean_record()
            ndjson_str = generator.format_ndjson(record)
            
            self.assertIsInstance(ndjson_str, str)
            self.assertTrue(ndjson_str.endswith('\n'))
            
        except Exception as e:
            self.fail(f"NDJSON formatting failed: {e}")

    def test_format_influx_line(self):
        """Test InfluxDB line protocol formatting"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                logger=self.logger
            )
            
            record = generator.generate_clean_record()
            influx_str = generator.format_influx_line(record)
            
            self.assertIsInstance(influx_str, str)
            self.assertTrue(influx_str.endswith('\n'))
            
        except Exception as e:
            self.fail(f"InfluxDB formatting failed: {e}")

    def test_generate_batch_with_faults(self):
        """Test batch generation with fault control"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                enable_fault_injection=True,
                fault_rate=0.5,
                logger=self.logger
            )
            
            batch_size = 10
            records, fault_details = generator.generate_batch_with_faults(
                batch_size=batch_size,
                fault_ratio=0.3
            )
            
            self.assertEqual(len(records), batch_size)
            self.assertIsInstance(fault_details, list)
            
            for record in records:
                self.assertIsInstance(record, TelemetryRecord)
                
        except Exception as e:
            self.fail(f"Batch generation with faults failed: {e}")

    def test_configure_fault_injection(self):
        """Test dynamic fault injection configuration"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                enable_fault_injection=False,
                logger=self.logger
            )
            
            # Test enabling fault injection
            generator.configure_fault_injection(
                enable=True,
                fault_rate=0.1,
                fault_types=["out_of_range", "wrong_type"]
            )
            
            self.assertTrue(generator.fault_enabled)
            self.assertIsNotNone(generator.fault_injector)
            
            # Test disabling fault injection
            generator.configure_fault_injection(enable=False)
            
            self.assertFalse(generator.fault_enabled)
            self.assertIsNone(generator.fault_injector)
            
        except Exception as e:
            self.fail(f"Fault injection configuration failed: {e}")

    def test_get_fault_statistics(self):
        """Test fault statistics retrieval"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                enable_fault_injection=True,
                fault_rate=1.0,  # Force faults
                logger=self.logger
            )
            
            # Generate some faulty records
            for _ in range(5):
                generator.generate_faulty_record()
            
            stats = generator.get_fault_statistics()
            
            self.assertIsNotNone(stats)
            self.assertIsInstance(stats, dict)
            self.assertIn("total_records", stats)
            
        except Exception as e:
            self.fail(f"Fault statistics retrieval failed: {e}")

    def test_get_fault_statistics_when_disabled(self):
        """Test fault statistics when fault injection is disabled"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                enable_fault_injection=False,
                logger=self.logger
            )
            
            stats = generator.get_fault_statistics()
            self.assertIsNone(stats)
            
        except Exception as e:
            self.fail(f"Fault statistics when disabled failed: {e}")

    def test_reset_fault_statistics(self):
        """Test fault statistics reset"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                enable_fault_injection=True,
                fault_rate=1.0,
                logger=self.logger
            )
            
            # Generate some records and reset
            generator.generate_faulty_record()
            generator.reset_fault_statistics()
            
            stats = generator.get_fault_statistics()
            self.assertEqual(stats["total_records"], 0)
            
        except Exception as e:
            self.fail(f"Fault statistics reset failed: {e}")

    def test_save_fault_config(self):
        """Test fault configuration saving"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                enable_fault_injection=True,
                fault_rate=0.1,
                logger=self.logger
            )
            
            config_path = os.path.join(self.temp_dir, "saved_config.json")
            generator.save_fault_config(config_path)
            
            self.assertTrue(os.path.exists(config_path))
            
            # Verify the saved config is valid JSON
            with open(config_path, 'r') as f:
                saved_config = json.load(f)
                self.assertIn("global_fault_rate", saved_config)
                
        except Exception as e:
            self.fail(f"Fault config saving failed: {e}")

    def test_save_fault_config_when_disabled(self):
        """Test fault configuration saving when disabled"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                enable_fault_injection=False,
                logger=self.logger
            )
            
            with self.assertRaises(ValueError):
                generator.save_fault_config("test.json")
                
        except Exception as e:
            self.fail(f"Fault config saving when disabled test failed: {e}")

    def test_get_enhanced_schema_info(self):
        """Test schema information retrieval"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                logger=self.logger
            )
            
            schema_info = generator.get_enhanced_schema_info()
            
            self.assertIsInstance(schema_info, dict)
            self.assertIn("schema_name", schema_info)
            self.assertEqual(schema_info["schema_name"], "test_schema")
            
        except Exception as e:
            self.fail(f"Schema info retrieval failed: {e}")

    def test_context_manager(self):
        """Test context manager functionality"""
        try:
            with EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                logger=self.logger
            ) as generator:
                self.assertIsNotNone(generator)
                record = generator.generate_clean_record()
                self.assertIsInstance(record, TelemetryRecord)
                
        except Exception as e:
            self.fail(f"Context manager test failed: {e}")

    def test_string_representation(self):
        """Test string representation"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                logger=self.logger
            )
            
            repr_str = repr(generator)
            self.assertIsInstance(repr_str, str)
            self.assertIn("EnhancedTelemetryGeneratorPro", repr_str)
            
        except Exception as e:
            self.fail(f"String representation test failed: {e}")

    @patch('telemetry_generator.GPUAcceleratedGenerator')
    def test_gpu_initialization_failure(self, mock_gpu):
        """Test GPU initialization failure handling"""
        mock_gpu.side_effect = Exception("GPU not available")
        
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                enable_gpu=True,
                logger=self.logger
            )
            
            self.assertIsNone(generator.gpu_generator)
            
        except Exception as e:
            self.fail(f"GPU initialization failure test failed: {e}")

    def test_sequential_record_generation(self):
        """Test that sequence IDs are generated correctly"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                logger=self.logger
            )
            
            records = []
            for _ in range(5):
                record = generator.generate_clean_record()
                records.append(record)
            
            # Check sequence IDs are incremental
            for i in range(1, len(records)):
                self.assertEqual(
                    records[i].sequence_id, 
                    records[i-1].sequence_id + 1
                )
                
        except Exception as e:
            self.fail(f"Sequential record generation test failed: {e}")

    def test_custom_record_type(self):
        """Test generation with custom record type"""
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                logger=self.logger
            )
            
            record = generator.generate_clean_record(record_type=RecordType.EVENT)
            
            self.assertEqual(record.record_type, RecordType.EVENT)
            
        except Exception as e:
            self.fail(f"Custom record type test failed: {e}")


class TestFaultInjectionIntegration(unittest.TestCase):
    """Integration tests for fault injection functionality"""

    # def setUp(self):
    #     """Set up test fixtures"""
    #     self.test_schema = {
    #         "schema_name": "fault_test_schema",
    #         "version": "1.0",
    #         "endianness": "little",
    #         "fields": [
    #             {
    #                 "name": "test_field",
    #                 "type": "uint32",
    #                 "bits": 32,
    #                 "start_bit": 0,
    #                 "end_bit": 31,
    #                 "desc": "Test field"
    #             }
    #         ]
    #     }
        
    #     # Create temporary directory and types file
    #     self.temp_dir = tempfile.mkdtemp()
    #     self.types_file = os.path.join(self.temp_dir, "types.json")
        
    #     # Create test types file with correct structure
    #     test_types = {
    #         "uint8": "np.uint8", 
    #         "int8": "np.int8", 
    #         "uint16": "np.uint16", 
    #         "uint32": "np.uint32",
    #         "uint64": "np.uint64",
    #         "bytes": "np.bytes_"
    #     }
    #     with open(self.types_file, 'w') as f:
    #         json.dump(test_types, f)
        
    #     self.logger = logging.getLogger('fault_test_logger')

    # def tearDown(self):
    #     """Clean up after test"""
    #     try:
    #         os.unlink(self.types_file)
    #         os.rmdir(self.temp_dir)
    #     except OSError:
    #         pass

    # def test_fault_injection_integration(self):
    #     """Test fault injection integration with record generation"""
    #     try:
    #         generator = EnhancedTelemetryGeneratorPro(
    #             schema_dict=self.test_schema,
    #             types_file=self.types_file,
    #             enable_fault_injection=True,
    #             fault_rate=1.0,  # Force faults
    #             fault_types=["out_of_range"],
    #             logger=self.logger
    #         )
            
    #         record, fault_details = generator.generate_enhanced_record(inject_faults=True)
            
    #         self.assertIsInstance(record, TelemetryRecord)
    #         self.assertIsInstance(fault_details, list)
            
    #     except Exception as e:
    #         self.fail(f"Fault injection integration test failed: {e}")
    def setUp(self):
        self.test_schema = {"schema_name": "fault_test_schema","version": "1.0","endianness": "little",
                            "fields":[{"name":"test_field","type":"uint32","bits":32,"start_bit":0,"end_bit":31,"desc":"Test field"}]}
        self.temp_dir = tempfile.mkdtemp()
        self.types_file = os.path.join(self.temp_dir, "types.json")
        test_types = {"uint8": "np.uint8", "int8": "np.int8", "uint16": "np.uint16", "uint32": "np.uint32", "uint64": "np.uint64", "bytes": "np.bytes_"}
        with open(self.types_file, 'w') as f:
            json.dump(test_types, f)
        self.logger = logging.getLogger('fault_test_logger')

    def tearDown(self):
        try:
            os.unlink(self.types_file)
            os.rmdir(self.temp_dir)
        except OSError:
            pass

    def test_fault_injection_integration(self):
        try:
            generator = EnhancedTelemetryGeneratorPro(
                schema_dict=self.test_schema,
                types_file=self.types_file,
                enable_fault_injection=True,
                fault_rate=1.0,
                fault_types=["out_of_range"],
                logger=self.logger
            )

            record, fault_details = generator.generate_enhanced_record(inject_faults=True)
            self.assertIsInstance(record, TelemetryRecord)
            self.assertIsInstance(fault_details, list)

        except Exception as e:
            self.fail(f"Fault injection integration test failed: {e}")

if __name__ == '__main__':
    logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    unittest.main(verbosity=2)