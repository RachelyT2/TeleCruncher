import unittest
import tempfile
import json
from click.testing import CliRunner
from unittest import mock

from telemetry_generator.cli import (
    generate,
    list_fault_types,
    validate_binary_schema,
    detect_schema_format_binary,
    detect_schema_format_legacy
)

class TestTelemetryCLI(unittest.TestCase):
    def setUp(self):
        self.runner = CliRunner()

    def test_cli_generate_missing_schema(self):
        result = self.runner.invoke(generate, ['--schema', 'nonexistent.json'])
        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("does not exist", result.output)

    def test_cli_generate_with_valid_schema(self):
        schema_json = {
            "schema_name": "test_schema",
            "endianness": "little",
            "total_bits": 32,
            "fields": [{"name": "field1", "type": "int"}]
        }
        with tempfile.NamedTemporaryFile('w+', delete=False) as tmp_file:
            json.dump(schema_json, tmp_file)
            tmp_file_path = tmp_file.name

        result = self.runner.invoke(generate, ['--schema', tmp_file_path])
        self.assertEqual(result.exit_code, 0)

    def test_cli_list_fault_types(self):
        # מוקים את הפונקציה get_available_fault_types
        with mock.patch('telemetry_generator.cli.get_available_fault_types', return_value=['FAULT1', 'FAULT2']):
            result = self.runner.invoke(list_fault_types)
            self.assertEqual(result.exit_code, 0)
            self.assertIn('FAULT1', result.output)
            self.assertIn('FAULT2', result.output)

class TestTelemetryUtils(unittest.TestCase):
    def _write_temp_schema(self, schema_dict):
        with tempfile.NamedTemporaryFile('w+', delete=False) as tmp_file:
            json.dump(schema_dict, tmp_file)
            return tmp_file.name

    def test_validate_binary_schema_success(self):
        schema_json = {
            "schema_name": "test_schema",
            "endianness": "little",
            "total_bits": 32,
            "fields": [{"name": "field1", "type": "int"}]
        }
        tmp_file_path = self._write_temp_schema(schema_json)
        result = validate_binary_schema(tmp_file_path)
        self.assertIsNotNone(result)

    def test_validate_schema_legacy_success(self):
        schema_json = {
            "schema_name": "legacy_schema",
            "endianness": "little",
            "total_bits": 32,
            "fields": [{"name": "field1", "type": "int"}]
        }
        tmp_file_path = self._write_temp_schema(schema_json)
        result = validate_binary_schema(tmp_file_path)
        self.assertIsNotNone(result)

    def test_detect_schema_format_binary_success(self):
        schema_json = {
            "schema_name": "binary_schema",
            "endianness": "little",
            "total_bits": 64,
            "fields": [{"name": "field1", "type": "int"}]
        }
        tmp_file_path = self._write_temp_schema(schema_json)
        result = detect_schema_format_binary(tmp_file_path)
        self.assertEqual(result['schema_name'], 'binary_schema')

    def test_detect_schema_format_legacy_success(self):
        schema_json = {
            "schema_name": "legacy_schema",
            "endianness": "big",
            "total_bits": 64,
            "fields": [{"name": "field1", "type": "int"}]
        }
        tmp_file_path = self._write_temp_schema(schema_json)
        result = detect_schema_format_legacy(tmp_file_path)
        self.assertEqual(result['schema_name'], 'legacy_schema')

if __name__ == '__main__':
    unittest.main()
