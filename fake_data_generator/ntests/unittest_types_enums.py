"""
Unit tests for types_and_enums.py
Tests for basic definitions, enums and data types for the telemetry system
"""

import unittest
from unittest.mock import patch
from telemetry_generator.types_and_enums import (
    Number, RecordType, OutputFormat, TelemetryRecord
)


class TestTypeAliases(unittest.TestCase):
    """Test type aliases"""
    
    def test_number_type_alias(self):
        """Test that Number type alias accepts int and float"""
        # These should work with type checking (though we can't test type checking at runtime)
        int_val: Number = 42
        float_val: Number = 3.14
        
        # Basic checks
        self.assertIsInstance(int_val, (int, float))
        self.assertIsInstance(float_val, (int, float))


class TestRecordTypeEnum(unittest.TestCase):
    """Test RecordType enum"""
    
    def test_enum_values(self):
        """Test that enum has correct values"""
        self.assertEqual(RecordType.UPDATE.value, "update")
        self.assertEqual(RecordType.EVENT.value, "event")
    
    def test_enum_membership(self):
        """Test enum membership"""
        self.assertIn(RecordType.UPDATE, RecordType)
        self.assertIn(RecordType.EVENT, RecordType)
    
    def test_enum_count(self):
        """Test that enum has exactly 2 members"""
        self.assertEqual(len(RecordType), 2)
    
    def test_enum_from_string(self):
        """Test creating enum from string value"""
        self.assertEqual(RecordType("update"), RecordType.UPDATE)
        self.assertEqual(RecordType("event"), RecordType.EVENT)
    
    def test_enum_invalid_string(self):
        """Test that invalid string raises ValueError"""
        with self.assertRaises(ValueError):
            RecordType("invalid")


class TestOutputFormatEnum(unittest.TestCase):
    """Test OutputFormat enum"""
    
    def test_enum_values(self):
        """Test that enum has correct values"""
        self.assertEqual(OutputFormat.BINARY.value, "binary")
        self.assertEqual(OutputFormat.INFLUX_LINE.value, "influx_line")
        self.assertEqual(OutputFormat.JSON.value, "json")
    
    def test_enum_membership(self):
        """Test enum membership"""
        self.assertIn(OutputFormat.BINARY, OutputFormat)
        self.assertIn(OutputFormat.INFLUX_LINE, OutputFormat)
        self.assertIn(OutputFormat.JSON, OutputFormat)
    
    def test_enum_count(self):
        """Test that enum has exactly 3 members"""
        self.assertEqual(len(OutputFormat), 3)
    
    def test_enum_from_string(self):
        """Test creating enum from string value"""
        self.assertEqual(OutputFormat("binary"), OutputFormat.BINARY)
        self.assertEqual(OutputFormat("influx_line"), OutputFormat.INFLUX_LINE)
        self.assertEqual(OutputFormat("json"), OutputFormat.JSON)
    
    def test_enum_invalid_string(self):
        """Test that invalid string raises ValueError"""
        with self.assertRaises(ValueError):
            OutputFormat("invalid")


class TestTelemetryRecord(unittest.TestCase):
    """Test TelemetryRecord dataclass"""
    
    def setUp(self):
        """Set up test data"""
        self.valid_data = {
            "temperature": 25.5,
            "pressure": 1013.25,
            "status": "normal"
        }
        
        self.valid_record = TelemetryRecord(
            record_type=RecordType.UPDATE,
            timestamp=1234567890,
            sequence_id=42,
            data=self.valid_data
        )
    
    def test_valid_initialization(self):
        """Test valid record initialization"""
        record = TelemetryRecord(
            record_type=RecordType.EVENT,
            timestamp=1234567890,
            sequence_id=1,
            data={"key": "value"}
        )
        
        self.assertEqual(record.record_type, RecordType.EVENT)
        self.assertEqual(record.timestamp, 1234567890)
        self.assertEqual(record.sequence_id, 1)
        self.assertEqual(record.data, {"key": "value"})
    
    def test_invalid_record_type(self):
        """Test that invalid record_type raises TypeError"""
        with self.assertRaises(ValueError) as context:
            TelemetryRecord(
                record_type="invalid",  # Should be RecordType enum
                timestamp=1234567890,
                sequence_id=1,
                data={"key": "value"}
            )
        
        self.assertIn("record_type must be RecordType", str(context.exception))
    
    def test_invalid_timestamp_type(self):
        """Test that non-int timestamp raises TypeError"""
        with self.assertRaises(ValueError) as context:
            TelemetryRecord(
                record_type=RecordType.UPDATE,
                timestamp="invalid",  # Should be int
                sequence_id=1,
                data={"key": "value"}
            )
        
        self.assertIn("timestamp must be int", str(context.exception))
    
    def test_negative_timestamp(self):
        """Test that negative timestamp raises ValueError"""
        with self.assertRaises(ValueError) as context:
            TelemetryRecord(
                record_type=RecordType.UPDATE,
                timestamp=-1,  # Should be non-negative
                sequence_id=1,
                data={"key": "value"}
            )
        
        self.assertIn("timestamp must be non-negative", str(context.exception))
    
    def test_invalid_sequence_id_type(self):
        """Test that non-int sequence_id raises TypeError"""
        with self.assertRaises(ValueError) as context:
            TelemetryRecord(
                record_type=RecordType.UPDATE,
                timestamp=1234567890,
                sequence_id="invalid",  # Should be int
                data={"key": "value"}
            )
        
        self.assertIn("sequence_id must be int", str(context.exception))
    
    def test_negative_sequence_id(self):
        """Test that negative sequence_id raises ValueError"""
        with self.assertRaises(ValueError) as context:
            TelemetryRecord(
                record_type=RecordType.UPDATE,
                timestamp=1234567890,
                sequence_id=-1,  # Should be non-negative
                data={"key": "value"}
            )
        
        self.assertIn("sequence_id must be non-negative", str(context.exception))
    
    def test_invalid_data_type(self):
        """Test that non-dict data raises TypeError"""
        with self.assertRaises(ValueError) as context:
            TelemetryRecord(
                record_type=RecordType.UPDATE,
                timestamp=1234567890,
                sequence_id=1,
                data="invalid"  # Should be dict
            )
        
        self.assertIn("data must be dict", str(context.exception))
    
    def test_empty_data(self):
        """Test that empty data dict raises ValueError"""
        with self.assertRaises(ValueError) as context:
            TelemetryRecord(
                record_type=RecordType.UPDATE,
                timestamp=1234567890,
                sequence_id=1,
                data={}  # Should not be empty
            )
        
        self.assertIn("data dictionary cannot be empty", str(context.exception))
    
    def test_to_dict_success(self):
        """Test successful conversion to dictionary"""
        result = self.valid_record.to_dict()
        
        expected = {
            "record_type": "update",
            "timestamp": 1234567890,
            "sequence_id": 42,
            "data": self.valid_data
        }
        
        self.assertEqual(result, expected)
        # Ensure data is copied, not referenced
        self.assertIsNot(result["data"], self.valid_record.data)
    
    def test_to_dict_with_exception(self):
        """Test to_dict when data.copy() raises exception"""
        # Create a mock data object that raises exception on copy
        mock_data = unittest.mock.MagicMock()
        mock_data.copy.side_effect = Exception("Copy failed")
        
        record = TelemetryRecord(
            record_type=RecordType.UPDATE,
            timestamp=1234567890,
            sequence_id=42,
            data={"valid": "data"}  # We'll replace this after validation
        )
        record.data = mock_data  # Replace after validation
        
        with self.assertRaises(RuntimeError) as context:
            record.to_dict()
        
        self.assertIn("Failed to convert record to dict", str(context.exception))
    
    def test_from_dict_success(self):
        """Test successful creation from dictionary"""
        data = {
            "record_type": "event",
            "timestamp": 9876543210,
            "sequence_id": 123,
            "data": {"sensor": "temp", "value": 22.5}
        }
        
        record = TelemetryRecord.from_dict(data)
        
        self.assertEqual(record.record_type, RecordType.EVENT)
        self.assertEqual(record.timestamp, 9876543210)
        self.assertEqual(record.sequence_id, 123)
        self.assertEqual(record.data, {"sensor": "temp", "value": 22.5})
    
    def test_from_dict_with_defaults(self):
        """Test from_dict with missing optional fields"""
        data = {
            "record_type": "update",
            "data": {"key": "value"}
        }
        
        record = TelemetryRecord.from_dict(data)
        
        self.assertEqual(record.record_type, RecordType.UPDATE)
        self.assertEqual(record.timestamp, 0)  # Default value
        self.assertEqual(record.sequence_id, 0)  # Default value
        self.assertEqual(record.data, {"key": "value"})
    
    def test_from_dict_invalid_record_type(self):
        """Test from_dict with invalid record_type"""
        data = {
            "record_type": "invalid_type",
            "timestamp": 1234567890,
            "sequence_id": 1,
            "data": {"key": "value"}
        }
        
        with self.assertRaises(RuntimeError) as context:
            TelemetryRecord.from_dict(data)
        
        self.assertIn("Invalid record_type", str(context.exception))
    
    def test_from_dict_missing_record_type(self):
        """Test from_dict with missing record_type"""
        data = {
            "timestamp": 1234567890,
            "sequence_id": 1,
            "data": {"key": "value"}
        }
        
        with self.assertRaises(RuntimeError) as context:
            TelemetryRecord.from_dict(data)
        
        self.assertIn("Invalid record_type", str(context.exception))
    
    def test_from_dict_empty_data_default(self):
        """Test from_dict with missing data field gets empty dict default"""
        data = {
            "record_type": "update",
            "timestamp": 1234567890,
            "sequence_id": 1
        }
        
        # This should raise RuntimeError because empty data dict is not allowed
        with self.assertRaises(RuntimeError) as context:
            TelemetryRecord.from_dict(data)
        
        self.assertIn("data dictionary cannot be empty", str(context.exception))
    
    def test_from_dict_with_exception_in_constructor(self):
        """Test from_dict when TelemetryRecord constructor raises exception"""
        data = {
            "record_type": "update",
            "timestamp": -1,  # This will cause validation error
            "sequence_id": 1,
            "data": {"key": "value"}
        }
        
        with self.assertRaises(RuntimeError) as context:
            TelemetryRecord.from_dict(data)
        
        self.assertIn("Failed to create record from dict", str(context.exception))
    
    def test_round_trip_conversion(self):
        """Test that to_dict and from_dict are inverse operations"""
        original = self.valid_record
        dict_repr = original.to_dict()
        reconstructed = TelemetryRecord.from_dict(dict_repr)
        
        self.assertEqual(original.record_type, reconstructed.record_type)
        self.assertEqual(original.timestamp, reconstructed.timestamp)
        self.assertEqual(original.sequence_id, reconstructed.sequence_id)
        self.assertEqual(original.data, reconstructed.data)
    
    def test_data_immutability_in_to_dict(self):
        """Test that modifying returned dict doesn't affect original record"""
        dict_repr = self.valid_record.to_dict()
        dict_repr["data"]["new_key"] = "new_value"
        
        # Original data should be unchanged
        self.assertNotIn("new_key", self.valid_record.data)


if __name__ == "__main__":
    # Run tests with verbose output
    unittest.main(verbosity=2)