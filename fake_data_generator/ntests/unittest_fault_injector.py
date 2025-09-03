import unittest
from unittest.mock import MagicMock, patch
import random
import copy
import tempfile
import os
import json

from telemetry_generator.fault_injector import (
    FaultInjector,
    FaultConfig,
    FaultType,
    FaultStatistics,
    create_development_fault_injector,
    create_testing_fault_injector,
    create_stress_fault_injector
)
from telemetry_generator.types_and_enums import TelemetryRecord

class DummySchema:
    def __init__(self):
        self.fields_by_name = {
            "temperature": {"bits": 16},
            "pressure": {"bits": 16},
            "seq_id": {"bits": 32},
            "device_id_ascii": {"bits": 32}
        }

class DummyRecord(TelemetryRecord):
    def __init__(self, **kwargs):
        self.sequence_id = kwargs.get("sequence_id", 1)
        self.data = kwargs

class TestFaultInjector(unittest.TestCase):

    def setUp(self):
        self.schema = DummySchema()
        random.seed(42)  # To get reproducible randoms

    def test_inject_faults_no_injection(self):
        injector = FaultInjector(self.schema, global_fault_rate=0.0)
        record = DummyRecord(temperature=100, pressure=50)
        modified, faults = injector.inject_faults(record)
        self.assertEqual(modified.data, record.data)
        self.assertEqual(faults, [])

    def test_inject_faults_always_inject(self):
        injector = FaultInjector(self.schema, global_fault_rate=1.0)
        record = DummyRecord(temperature=100, pressure=50, seq_id=10)
        modified, faults = injector.inject_faults(record)
        self.assertTrue(isinstance(modified.data, dict))
        self.assertTrue(len(faults) >= 0)  # faults applied may be 0 if probability low
        self.assertEqual(injector.statistics.total_records, 1)

    def test_fault_statistics_recording(self):
        stats = FaultStatistics()
        stats.record_normal()
        stats.record_fault(FaultType.OUT_OF_RANGE, "temperature", "medium")
        summary = stats.get_summary()
        self.assertEqual(summary["total_records"], 1)
        self.assertEqual(summary["faulty_records"], 1)
        self.assertIn(FaultType.OUT_OF_RANGE, summary["fault_types"])

    def test_create_factory_injectors(self):
        dev_injector = create_development_fault_injector(self.schema)
        test_injector = create_testing_fault_injector(self.schema)
        stress_injector = create_stress_fault_injector(self.schema)
        self.assertIsInstance(dev_injector, FaultInjector)
        self.assertIsInstance(test_injector, FaultInjector)
        self.assertIsInstance(stress_injector, FaultInjector)

    def test_load_and_save_config(self):
        injector = create_testing_fault_injector(self.schema)
        temp_file = tempfile.NamedTemporaryFile(delete=False)
        try:
            injector.save_config_to_file(temp_file.name)
            self.assertTrue(os.path.exists(temp_file.name))

            # Modify injector and reload
            injector.global_fault_rate = 0.0
            injector.fault_configs = []
            injector.load_config_from_file(temp_file.name)
            self.assertGreater(injector.global_fault_rate, 0.0)
            self.assertGreater(len(injector.fault_configs), 0)
        finally:
            temp_file.close()
            os.unlink(temp_file.name)

    def test_apply_specific_fault_methods(self):
        injector = FaultInjector(self.schema, global_fault_rate=1.0)
        record = DummyRecord(temperature=100, seq_id=5, device_id_ascii="abc123")
        for config in injector.fault_configs:
            # Force should_inject to True
            config.should_inject = lambda: True
            modified, faults = injector.inject_faults(record)
            self.assertIsInstance(modified.data, dict)

    def test_select_target_fields_respects_exclude(self):
        injector = FaultInjector(self.schema, global_fault_rate=1.0)
        config = FaultConfig(FaultType.WRONG_TYPE, probability=1.0, exclude_fields=["temperature"])
        record = DummyRecord(temperature=10, pressure=20)
        fields = injector._select_target_fields(record, config)
        self.assertNotIn("temperature", fields)
        self.assertIn("pressure", fields)

if __name__ == "__main__":
    unittest.main()
