import unittest
from unittest.mock import MagicMock, patch
import math
import time

from telemetry_generator import utilities
from telemetry_generator import gpu_batch_generator

from telemetry_generator.types_and_enums import OutputFormat

class TestTelemetryUtilities(unittest.TestCase):

    def setUp(self):
        # Mock schema processor
        self.mock_schema = MagicMock()
        self.mock_schema.schema_name = "test_schema"
        self.mock_schema.endianness = "little"
        self.mock_schema.total_bits = 64
        self.mock_schema.validation = {}
        self.mock_schema.fields = [
            {"name": "field1", "type": "int", "bits": 8, "start_bit": 0, "end_bit": 7, "desc": "desc1"},
            {"name": "field2", "type": "float", "bits": 32, "start_bit": 8, "end_bit": 39, "desc": "desc2"}
        ]
        self.util = utilities.TelemetryUtilities(self.mock_schema)

    def test_get_schema_info(self):
        info = self.util.get_schema_info()
        self.assertEqual(info["schema_name"], "test_schema")
        self.assertEqual(info["total_bits"], 64)
        self.assertEqual(info["fields_count"], 2)
        self.assertEqual(len(info["fields"]), 2)
        self.assertEqual(info["fields"][0]["name"], "field1")

    def test_estimate_storage_binary(self):
        result = self.util.estimate_storage_requirements(10, output_format=OutputFormat.BINARY)
        expected_bytes = 10 * math.ceil(64/8)
        self.assertEqual(result["uncompressed_bytes"], expected_bytes)
        self.assertEqual(result["compressed_bytes"], expected_bytes)

    def test_estimate_storage_json(self):
        result = self.util.estimate_storage_requirements(5, output_format=OutputFormat.JSON, compression_ratio=0.5)
        expected_bytes = 5 * math.ceil(64/8) * 4
        self.assertEqual(result["uncompressed_bytes"], expected_bytes)
        self.assertEqual(result["compressed_bytes"], int(expected_bytes * 0.5))

    def test_estimate_storage_influxdb(self):
        # השתמש ב-output_format שמוגדר ב-enum שלך, לדוגמה: JSON או INFLUXDB אם קיים
        result = self.util.estimate_storage_requirements(2, output_format=OutputFormat.INFLUXDB, compression_ratio=0.25)
        expected_bytes = 2 * math.ceil(64/8) * 3  # חישוב BASE_SIZE כמו בקוד
        self.assertEqual(result["compressed_bytes"], int(expected_bytes * 0.25))

    def test_get_schema_info_invalid(self):
        bad_schema = MagicMock()
        del bad_schema.fields  # remove fields to trigger AttributeError
        util_bad = utilities.TelemetryUtilities(bad_schema)
        with self.assertRaises(ValueError):
            util_bad.get_schema_info()


class TestBenchmarkRunner(unittest.TestCase):

    def setUp(self):
        self.mock_gen = MagicMock()
        self.mock_gen.generate_enhanced_record = MagicMock()
        self.mock_gpu_gen = MagicMock()

    def test_benchmark_generation_speed_regular_only(self):
        runner = utilities.BenchmarkRunner(self.mock_gen)
        self.mock_gen.generate_enhanced_record.side_effect = lambda: time.sleep(0.001)
        result = runner.benchmark_generation_speed(test_records=5, use_gpu=False)
        self.assertIn("regular_records_per_sec", result)
        self.assertNotIn("gpu_records_per_sec", result)

    def test_benchmark_generation_speed_with_gpu(self):
        runner = utilities.BenchmarkRunner(self.mock_gen, gpu_generator=self.mock_gpu_gen)
        mock_batch_gen = MagicMock()
        mock_batch_gen.generate_batch_gpu_accelerated.side_effect = lambda batch_size: [0]*batch_size
        with patch('telemetry_generator.gpu_batch_generator.GPUBatchGenerator', return_value=mock_batch_gen):
            result = runner.benchmark_generation_speed(test_records=10, use_gpu=True, batch_size=2)
            
            self.assertIn("gpu_records_per_sec", result)
            self.assertIn("gpu_speedup", result)


    def test_benchmark_regular_exception(self):
        self.mock_gen.generate_enhanced_record.side_effect = Exception("fail")
        runner = utilities.BenchmarkRunner(self.mock_gen)
        with self.assertRaises(RuntimeError):
            runner.benchmark_generation_speed(test_records=1)


class TestFactoryMethods(unittest.TestCase):

    def test_from_cli_params_success(self):
        class DummyGen:
            def __init__(self, schema_file, enable_gpu=False, output_dir='.', logger=None):
                self.schema_file = schema_file
                self.enable_gpu = enable_gpu
                self.output_dir = output_dir
                self.logger = logger

        instance = utilities.FactoryMethods.from_cli_params(DummyGen, "schema.json", gpu=True, output_dir="/tmp")
        self.assertEqual(instance.schema_file, "schema.json")
        self.assertTrue(instance.enable_gpu)
        self.assertEqual(instance.output_dir, "/tmp")

    def test_from_cli_params_invalid(self):
        class DummyGen:
            def __init__(self, a, b):
                pass

        with self.assertRaises(ValueError):
            utilities.FactoryMethods.from_cli_params(DummyGen, "schema.json")


if __name__ == "__main__":
    unittest.main()
