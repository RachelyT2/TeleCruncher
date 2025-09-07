"""
test_formatters.py
Comprehensive test suite for formatters module
"""

import unittest
import json
import math
from unittest.mock import Mock
from typing import Dict, Any

# Import the modules to test
from telemetry_generator.formatters import OutputFormatter
from telemetry_generator.types_and_enums import TelemetryRecord, RecordType


class TestOutputFormatter(unittest.TestCase):
    """Test suite for OutputFormatter class"""

    def setUp(self):
        """Set up test fixtures before each test method"""
        # Create formatter instance
        self.schema_name = "test_schema"
        self.formatter = OutputFormatter(self.schema_name)
        
        # Create sample telemetry record for testing
        self.sample_data = {
            "temperature": 23.5,
            "humidity": 65,
            "device_id": "sensor_001",
            "status": True,
            "error_count": 0
        }
        
        self.sample_record = TelemetryRecord(
            record_type=RecordType.UPDATE,
            timestamp=1700000000123456789,
            sequence_id=42,
            data=self.sample_data
        )

    def test_initialization(self):
        """Test OutputFormatter initialization"""
        try:
            formatter = OutputFormatter("my_schema")
            self.assertEqual(formatter.schema_name, "my_schema")
            
            # Test with empty schema name
            empty_formatter = OutputFormatter("")
            self.assertEqual(empty_formatter.schema_name, "")
            
        except Exception as e:
            self.fail(f"OutputFormatter initialization failed: {e}")

    def test_format_json_basic(self):
        """Test basic JSON formatting"""
        try:
            json_str = self.formatter.format_json(self.sample_record)
            
            # Validate it's a string
            self.assertIsInstance(json_str, str)
            
            # Parse and validate JSON structure
            parsed = json.loads(json_str)
            self.assertIsInstance(parsed, dict)
            
            # Check required fields
            self.assertEqual(parsed["schema"], self.schema_name)
            self.assertEqual(parsed["type"], "update")
            self.assertEqual(parsed["timestamp"], 1700000000123456789)
            self.assertEqual(parsed["sequence_id"], 42)
            self.assertEqual(parsed["data"], self.sample_data)
            
        except Exception as e:
            self.fail(f"Basic JSON formatting failed: {e}")

    def test_format_json_event_record(self):
        """Test JSON formatting with EVENT record type"""
        try:
            event_record = TelemetryRecord(
                record_type=RecordType.EVENT,
                timestamp=1700000000000000000,
                sequence_id=100,
                data={"event": "startup", "version": "1.0"}
            )
            
            json_str = self.formatter.format_json(event_record)
            parsed = json.loads(json_str)
            
            self.assertEqual(parsed["type"], "event")
            self.assertEqual(parsed["data"]["event"], "startup")
            
        except Exception as e:
            self.fail(f"Event record JSON formatting failed: {e}")

    def test_format_json_empty_data(self):
        """Test JSON formatting with minimal data (since empty data is not allowed)"""
        try:
            # Since TelemetryRecord doesn't allow empty data, test with minimal data
            minimal_record = TelemetryRecord(
                record_type=RecordType.UPDATE,
                timestamp=1700000000000000000,
                sequence_id=1,
                data={"minimal_field": "minimal_value"}
            )
            
            json_str = self.formatter.format_json(minimal_record)
            parsed = json.loads(json_str)
            
            self.assertEqual(parsed["data"], {"minimal_field": "minimal_value"})
            
        except Exception as e:
            self.fail(f"Minimal data JSON formatting failed: {e}")

    def test_format_json_complex_data_types(self):
        """Test JSON formatting with complex data types"""
        try:
            complex_data = {
                "string": "test_string",
                "integer": 123,
                "float": 45.67,
                "boolean": True,
                "null_value": None,
                "nested_dict": {"key": "value"},
                "list": [1, 2, 3],
                "unicode": "test_ñoño_字符"
            }
            
            complex_record = TelemetryRecord(
                record_type=RecordType.UPDATE,
                timestamp=1700000000000000000,
                sequence_id=1,
                data=complex_data
            )
            
            json_str = self.formatter.format_json(complex_record)
            parsed = json.loads(json_str)
            
            self.assertEqual(parsed["data"], complex_data)
            
        except Exception as e:
            self.fail(f"Complex data types JSON formatting failed: {e}")

    def test_format_json_invalid_record(self):
        """Test JSON formatting with invalid record"""
        try:
            # Test with None record
            with self.assertRaises((AttributeError, ValueError, RuntimeError)):
                self.formatter.format_json(None)
                
            # Test with record containing non-serializable data
            invalid_record = TelemetryRecord(
                record_type=RecordType.UPDATE,
                timestamp=1700000000000000000,
                sequence_id=1,
                data={"func": lambda x: x}  # Functions are not JSON serializable
            )
            
            with self.assertRaises((ValueError, RuntimeError)):
                self.formatter.format_json(invalid_record)
                
        except Exception as e:
            self.fail(f"Invalid record JSON formatting test failed: {e}")

    def test_format_ndjson_basic(self):
        """Test basic NDJSON formatting"""
        try:
            ndjson_str = self.formatter.format_ndjson(self.sample_record)
            
            # Validate it's a string ending with newline
            self.assertIsInstance(ndjson_str, str)
            self.assertTrue(ndjson_str.endswith('\n'))
            
            # Remove newline and parse JSON
            json_part = ndjson_str.rstrip('\n')
            parsed = json.loads(json_part)
            
            # Check structure (note: NDJSON uses 'seq_id' instead of 'sequence_id')
            self.assertEqual(parsed["schema"], self.schema_name)
            self.assertEqual(parsed["type"], "update")
            self.assertEqual(parsed["timestamp"], 1700000000123456789)
            self.assertEqual(parsed["seq_id"], 42)
            self.assertEqual(parsed["data"], self.sample_data)
            
            # Verify compact formatting (no spaces after separators)
            self.assertNotIn(', ', json_part)
            self.assertNotIn(': ', json_part)
            
        except Exception as e:
            self.fail(f"Basic NDJSON formatting failed: {e}")

    def test_format_ndjson_multiple_records(self):
        """Test NDJSON formatting for multiple records"""
        try:
            records = []
            for i in range(3):
                record = TelemetryRecord(
                    record_type=RecordType.UPDATE,
                    timestamp=1700000000000000000 + i,
                    sequence_id=i + 1,
                    data={"value": i * 10}
                )
                records.append(record)
            
            # Format all records
            ndjson_lines = []
            for record in records:
                ndjson_lines.append(self.formatter.format_ndjson(record))
            
            # Verify each line is valid JSON
            for i, line in enumerate(ndjson_lines):
                self.assertTrue(line.endswith('\n'))
                parsed = json.loads(line.rstrip('\n'))
                self.assertEqual(parsed["seq_id"], i + 1)
                self.assertEqual(parsed["data"]["value"], i * 10)
                
        except Exception as e:
            self.fail(f"Multiple records NDJSON formatting failed: {e}")

    def test_format_ndjson_invalid_record(self):
        """Test NDJSON formatting with invalid record"""
        try:
            # Test with None record
            with self.assertRaises((AttributeError, ValueError, RuntimeError)):
                self.formatter.format_ndjson(None)
                
            # Test with non-serializable data
            invalid_record = TelemetryRecord(
                record_type=RecordType.UPDATE,
                timestamp=1700000000000000000,
                sequence_id=1,
                data={"set": {1, 2, 3}}  # Sets are not JSON serializable
            )
            
            with self.assertRaises((ValueError, RuntimeError)):
                self.formatter.format_ndjson(invalid_record)
                
        except Exception as e:
            self.fail(f"Invalid record NDJSON formatting test failed: {e}")

    def test_format_influx_line_basic(self):
        """Test basic InfluxDB line protocol formatting"""
        try:
            influx_str = self.formatter.format_influx_line(self.sample_record)
            
            # Validate it's a string ending with newline
            self.assertIsInstance(influx_str, str)
            self.assertTrue(influx_str.endswith('\n'))
            
            # Parse line protocol format
            line = influx_str.rstrip('\n')
            parts = line.split(' ')
            
            # Should have 3 parts: measurement_with_tags, fields, timestamp
            self.assertEqual(len(parts), 3)
            
            # Check measurement and tags part
            measurement_tags = parts[0]
            self.assertTrue(measurement_tags.startswith('telemetry,'))
            self.assertIn('schema=test_schema', measurement_tags)
            self.assertIn('type=update', measurement_tags)
            self.assertIn('seq_id=42', measurement_tags)
            
            # Check fields part
            fields = parts[1]
            self.assertIn('temperature=23.5', fields)
            self.assertIn('humidity=65i', fields)
            self.assertIn('device_id="sensor_001"', fields)
            self.assertIn('status=true', fields)  # Boolean lowercase
            self.assertIn('error_count=0i', fields)
            
            # Check timestamp
            timestamp = parts[2]
            self.assertEqual(timestamp, '1700000000123456789')
            
        except Exception as e:
            self.fail(f"Basic InfluxDB formatting failed: {e}")

    def test_format_influx_line_custom_measurement(self):
        """Test InfluxDB formatting with custom measurement name"""
        try:
            influx_str = self.formatter.format_influx_line(
                self.sample_record, 
                measurement="custom_metric"
            )
            
            line = influx_str.rstrip('\n')
            self.assertTrue(line.startswith('custom_metric,'))
            
        except Exception as e:
            self.fail(f"Custom measurement InfluxDB formatting failed: {e}")

    def test_format_influx_line_string_escaping(self):
        """Test InfluxDB formatting with string escaping"""
        try:
            data_with_quotes = {
                "message": 'Hello "World"',
                "path": "C:\\Program Files\\App",
                "description": "Line 1\nLine 2"
            }
            
            record = TelemetryRecord(
                record_type=RecordType.EVENT,
                timestamp=1700000000000000000,
                sequence_id=1,
                data=data_with_quotes
            )
            
            influx_str = self.formatter.format_influx_line(record)
            line = influx_str.rstrip('\n')
            
            # Check that quotes are escaped
            self.assertIn('message="Hello \\"World\\""', line)
            
        except Exception as e:
            self.fail(f"String escaping InfluxDB formatting failed: {e}")

    def test_format_influx_line_data_types(self):
        """Test InfluxDB formatting with various data types"""
        try:
            varied_data = {
                "string_field": "text_value",
                "int_field": 100,
                "float_field": 3.14159,
                "bool_true": True,
                "bool_false": False,
                "zero_int": 0,
                "zero_float": 0.0,
                "negative_int": -50,
                "negative_float": -2.5
            }
            
            record = TelemetryRecord(
                record_type=RecordType.UPDATE,
                timestamp=1700000000000000000,
                sequence_id=1,
                data=varied_data
            )
            
            influx_str = self.formatter.format_influx_line(record)
            line = influx_str.rstrip('\n')
            fields_part = line.split(' ')[1]
            
            # Check field formatting
            self.assertIn('string_field="text_value"', fields_part)
            self.assertIn('int_field=100i', fields_part)
            self.assertIn('float_field=3.14159', fields_part)
            self.assertIn('bool_true=true', fields_part)
            self.assertIn('bool_false=false', fields_part)
            self.assertIn('zero_int=0i', fields_part)
            self.assertIn('zero_float=0.0', fields_part)
            self.assertIn('negative_int=-50i', fields_part)
            self.assertIn('negative_float=-2.5', fields_part)
            
        except Exception as e:
            self.fail(f"Data types InfluxDB formatting failed: {e}")

    def test_format_influx_line_invalid_float(self):
        """Test InfluxDB formatting with invalid float values"""
        try:
            invalid_data = {
                "inf_value": float('inf'),
                "neg_inf_value": float('-inf'),
                "nan_value": float('nan')
            }
            
            record = TelemetryRecord(
                record_type=RecordType.UPDATE,
                timestamp=1700000000000000000,
                sequence_id=1,
                data=invalid_data
            )
            
            with self.assertRaises(ValueError):
                self.formatter.format_influx_line(record)
                
        except Exception as e:
            self.fail(f"Invalid float InfluxDB formatting test failed: {e}")

    def test_format_influx_line_empty_data(self):
        """Test InfluxDB formatting error handling with minimal data"""
        try:
            # Since TelemetryRecord doesn't allow empty data, test error handling differently
            # Create a record with minimal data and then test the formatter's empty field validation
            minimal_record = TelemetryRecord(
                record_type=RecordType.UPDATE,
                timestamp=1700000000000000000,
                sequence_id=1,
                data={"test_field": "test_value"}
            )
            
            # Mock the record to have empty data after validation passes
            minimal_record.data = {}
            
            with self.assertRaises(ValueError):
                self.formatter.format_influx_line(minimal_record)
                
        except Exception as e:
            self.fail(f"Empty data InfluxDB formatting test failed: {e}")

    def test_format_influx_line_none_data(self):
        """Test InfluxDB formatting with None data"""
        try:
            # Create a record with None data (using mock to bypass validation)
            record = Mock()
            record.record_type.value = "update"
            record.timestamp = 1700000000000000000
            record.sequence_id = 1
            record.data = None
            
            with self.assertRaises((ValueError, RuntimeError)):
                self.formatter.format_influx_line(record)
                
        except Exception as e:
            self.fail(f"None data InfluxDB formatting test failed: {e}")

    def test_format_influx_line_non_dict_data(self):
        """Test InfluxDB formatting with non-dict data (should raise error)"""
        try:
            # Create record with list instead of dict
            record = Mock()
            record.record_type.value = "update"
            record.timestamp = 1700000000000000000
            record.sequence_id = 1
            record.data = [1, 2, 3]  # List instead of dict
            
            # Should raise an error because list doesn't have .copy() method or .items() method
            with self.assertRaises(RuntimeError):
                self.formatter.format_influx_line(record)
            
        except Exception as e:
            self.fail(f"Non-dict data InfluxDB formatting test failed: {e}")

    def test_prepare_json_array_data_basic(self):
        """Test JSON array data preparation"""
        try:
            result = self.formatter.prepare_json_array_data(self.sample_record)
            
            self.assertIsInstance(result, dict)
            self.assertEqual(result["schema"], self.schema_name)
            self.assertEqual(result["type"], "update")
            self.assertEqual(result["timestamp"], 1700000000123456789)
            self.assertEqual(result["sequence_id"], 42)
            self.assertEqual(result["data"], self.sample_data)
            
        except Exception as e:
            self.fail(f"JSON array data preparation failed: {e}")

    def test_prepare_json_array_data_event_type(self):
        """Test JSON array data preparation with event record"""
        try:
            event_record = TelemetryRecord(
                record_type=RecordType.EVENT,
                timestamp=1700000000000000000,
                sequence_id=999,
                data={"event_type": "error", "message": "System failure"}
            )
            
            result = self.formatter.prepare_json_array_data(event_record)
            
            self.assertEqual(result["type"], "event")
            self.assertEqual(result["sequence_id"], 999)
            self.assertEqual(result["data"]["event_type"], "error")
            
        except Exception as e:
            self.fail(f"Event type JSON array data preparation failed: {e}")

    def test_prepare_json_array_data_invalid_record(self):
        """Test JSON array data preparation with invalid record"""
        try:
            # Test with None record
            with self.assertRaises((AttributeError, ValueError, RuntimeError)):
                self.formatter.prepare_json_array_data(None)
                
            # Test with mock record missing attributes
            invalid_record = Mock()
            del invalid_record.record_type  # Remove required attribute
            
            with self.assertRaises((AttributeError, ValueError, RuntimeError)):
                self.formatter.prepare_json_array_data(invalid_record)
                
        except Exception as e:
            self.fail(f"Invalid record JSON array data preparation test failed: {e}")

    def test_schema_name_variations(self):
        """Test formatter with different schema name variations"""
        try:
            test_cases = [
                "simple_schema",
                "schema-with-hyphens",
                "schema_with_underscores",
                "Schema123",
                "UPPERCASE_SCHEMA",
                "schema.with.dots",
                "schema with spaces",
                "ñoño_schema_字符",
                ""  # Empty schema name
            ]
            
            for schema_name in test_cases:
                formatter = OutputFormatter(schema_name)
                
                # Test JSON formatting
                json_str = formatter.format_json(self.sample_record)
                parsed_json = json.loads(json_str)
                self.assertEqual(parsed_json["schema"], schema_name)
                
                # Test NDJSON formatting
                ndjson_str = formatter.format_ndjson(self.sample_record)
                parsed_ndjson = json.loads(ndjson_str.rstrip('\n'))
                self.assertEqual(parsed_ndjson["schema"], schema_name)
                
                # Test InfluxDB formatting (if schema name is not empty)
                if schema_name:  # InfluxDB may have issues with empty schema names
                    influx_str = formatter.format_influx_line(self.sample_record)
                    self.assertIn(f"schema={schema_name}", influx_str)
                
        except Exception as e:
            self.fail(f"Schema name variations test failed: {e}")

    def test_all_formats_consistency(self):
        """Test that all formats produce consistent core data"""
        try:
            # Generate all formats
            json_str = self.formatter.format_json(self.sample_record)
            ndjson_str = self.formatter.format_ndjson(self.sample_record)
            influx_str = self.formatter.format_influx_line(self.sample_record)
            array_data = self.formatter.prepare_json_array_data(self.sample_record)
            
            # Parse JSON formats
            json_data = json.loads(json_str)
            ndjson_data = json.loads(ndjson_str.rstrip('\n'))
            
            # Check consistency across JSON formats
            self.assertEqual(json_data["schema"], ndjson_data["schema"])
            self.assertEqual(json_data["type"], ndjson_data["type"])
            self.assertEqual(json_data["timestamp"], ndjson_data["timestamp"])
            # Note: JSON uses "sequence_id", NDJSON uses "seq_id"
            self.assertEqual(json_data["sequence_id"], ndjson_data["seq_id"])
            self.assertEqual(json_data["data"], ndjson_data["data"])
            
            # Check array data consistency
            self.assertEqual(json_data, array_data)
            
            # Check InfluxDB contains core information
            self.assertIn("test_schema", influx_str)
            self.assertIn("update", influx_str)
            self.assertIn("42", influx_str)
            self.assertIn("1700000000123456789", influx_str)
            
        except Exception as e:
            self.fail(f"Format consistency test failed: {e}")

    def test_performance_large_data(self):
        """Test formatter performance with large data sets"""
        try:
            # Create record with large data
            large_data = {}
            for i in range(1000):
                large_data[f"field_{i}"] = f"value_{i}" * 10  # Longer values
            
            large_record = TelemetryRecord(
                record_type=RecordType.UPDATE,
                timestamp=1700000000000000000,
                sequence_id=1,
                data=large_data
            )
            
            # Test all formats can handle large data
            json_str = self.formatter.format_json(large_record)
            self.assertIsInstance(json_str, str)
            self.assertGreater(len(json_str), 10000)  # Should be substantial
            
            ndjson_str = self.formatter.format_ndjson(large_record)
            self.assertTrue(ndjson_str.endswith('\n'))
            
            influx_str = self.formatter.format_influx_line(large_record)
            self.assertTrue(influx_str.endswith('\n'))
            
            array_data = self.formatter.prepare_json_array_data(large_record)
            self.assertIsInstance(array_data, dict)
            self.assertEqual(len(array_data["data"]), 1000)
            
        except Exception as e:
            self.fail(f"Large data performance test failed: {e}")


if __name__ == '__main__':
    # Run the tests
    unittest.main(verbosity=2)