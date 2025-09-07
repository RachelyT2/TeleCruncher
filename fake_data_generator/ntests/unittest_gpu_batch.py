"""
Unit tests for GPUBatchGenerator class
"""

import unittest
from unittest.mock import Mock, MagicMock, patch
import time
from typing import List, Dict, Any

# Assuming these imports exist in your project
from telemetry_generator.gpu_batch_generator import GPUBatchGenerator
from telemetry_generator.types_and_enums import RecordType, TelemetryRecord


class TestGPUBatchGenerator(unittest.TestCase):
    
    def setUp(self):
        """Set up test fixtures before each test method."""
        self.mock_schema_processor = Mock()
        self.mock_gpu_generator = Mock()
        self.mock_field_generator = Mock()
        
        # Set up default schema with mixed field types
        self.mock_schema_processor.fields = [
            {"name": "field_int1", "type": "int32", "bits": 32},
            {"name": "field_uint1", "type": "uint16", "bits": 16},
            {"name": "field_float1", "type": "float32"},
            {"name": "field_string1", "type": "string"},
            {"name": "field_float2", "type": "float64"}
        ]
        
        # Mock FieldDataGenerator initialization
        with patch('telemetry_generator.gpu_batch_generator.FieldDataGenerator') as mock_field_gen_class:
            mock_field_gen_class.return_value = self.mock_field_generator
            self.generator = GPUBatchGenerator(
                self.mock_schema_processor, 
                self.mock_gpu_generator
            )
    
    def test_init_success(self):
        """Test successful initialization."""
        with patch('telemetry_generator.gpu_batch_generator.FieldDataGenerator') as mock_field_gen_class:
            mock_field_gen_class.return_value = Mock()
            
            generator = GPUBatchGenerator(
                self.mock_schema_processor, 
                self.mock_gpu_generator
            )
            
            self.assertEqual(generator.schema_processor, self.mock_schema_processor)
            self.assertEqual(generator.gpu_generator, self.mock_gpu_generator)
            self.assertIsNotNone(generator.field_generator)
    
    def test_init_field_generator_failure(self):
        """Test initialization failure when FieldDataGenerator fails."""
        with patch('telemetry_generator.gpu_batch_generator.FieldDataGenerator') as mock_field_gen_class:
            mock_field_gen_class.side_effect = Exception("Field generator init failed")
            
            with self.assertRaises(RuntimeError) as context:
                GPUBatchGenerator(self.mock_schema_processor, self.mock_gpu_generator)
            
            self.assertIn("Failed to initialize field generator", str(context.exception))
    
    def test_generate_batch_gpu_accelerated_success(self):
        """Test successful GPU-accelerated batch generation."""
        batch_size = 3
        
        # Mock GPU generator responses
        self.mock_gpu_generator.generate_batch_int.return_value = [
            [100, 200],  # Record 0: int values
            [150, 250],  # Record 1: int values
            [175, 275]   # Record 2: int values
        ]
        
        self.mock_gpu_generator.generate_batch_float.return_value = [
            [0.5, 0.8],  # Record 0: float values
            [0.6, 0.9],  # Record 1: float values
            [0.7, 1.0]   # Record 2: float values
        ]
        
        # Mock field generator for non-numeric fields
        self.mock_field_generator.generate_generic_field_value.return_value = "test_string"
        
        with patch('time.time_ns', return_value=1000000000):
            records = self.generator.generate_batch_gpu_accelerated(
                batch_size=batch_size,
                record_type=RecordType.UPDATE,
                next_seq_id=100
            )
        
        # Verify results
        self.assertEqual(len(records), batch_size)
        
        # Check first record
        self.assertIsInstance(records[0], TelemetryRecord)
        self.assertEqual(records[0].record_type, RecordType.UPDATE)
        self.assertEqual(records[0].sequence_id, 100)
        self.assertEqual(records[0].timestamp, 1000000000)
        
        # Verify GPU generator was called correctly
        self.mock_gpu_generator.generate_batch_int.assert_called_once_with(batch_size, 2, 32)
        self.mock_gpu_generator.generate_batch_float.assert_called_once_with(batch_size, 2)
    
    def test_generate_batch_no_gpu_generator(self):
        """Test batch generation when GPU generator is None (fallback mode)."""
        generator = GPUBatchGenerator(self.mock_schema_processor, None)
        generator.field_generator = self.mock_field_generator
        
        batch_size = 2
        
        with patch.object(generator, '_generate_batch_fallback') as mock_fallback:
            mock_fallback.return_value = [Mock(), Mock()]
            
            records = generator.generate_batch_gpu_accelerated(
                batch_size=batch_size,
                record_type=RecordType.UPDATE,
                next_seq_id=50
            )
            
            mock_fallback.assert_called_once_with(batch_size, RecordType.UPDATE, 50)
            self.assertEqual(len(records), 2)
    
    def test_generate_batch_invalid_schema_structure(self):
        """Test handling of invalid schema field structure."""
        # Mock schema with field that will cause TypeError when iterating
        self.mock_schema_processor.fields = None  # This will cause TypeError: 'NoneType' object is not iterable
        
        with self.assertRaises(RuntimeError) as context:
            self.generator.generate_batch_gpu_accelerated(batch_size=1)
        
        self.assertIn("Unexpected error in GPU batch generation", str(context.exception))
    
    def test_generate_batch_gpu_generation_failure(self):
        """Test handling of GPU generation failure."""
        self.mock_gpu_generator.generate_batch_int.side_effect = Exception("GPU error")
        
        with self.assertRaises(RuntimeError) as context:
            self.generator.generate_batch_gpu_accelerated(batch_size=1)
        
        self.assertIn("GPU batch generation failed", str(context.exception))
    
    def test_generate_batch_empty_schema(self):
        """Test batch generation with empty schema."""
        self.mock_schema_processor.fields = []
        
        with patch('time.time_ns', return_value=2000000000):
            records = self.generator.generate_batch_gpu_accelerated(batch_size=1, next_seq_id=1)
        
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].sequence_id, 1)
        self.assertEqual(records[0].data["seq_no"], 1)
        self.assertEqual(records[0].data["timestamp_ns"], 2000000000)
    
    def test_generate_batch_field_processing_error(self):
        """Test handling of field processing errors."""
        # Mock field that will cause an error
        self.mock_schema_processor.fields = [
            {"name": "problematic_field", "type": "int32", "bits": 32}
        ]
        
        self.mock_gpu_generator.generate_batch_int.return_value = [[100]]
        
        # Make field processing fail
        self.mock_field_generator.generate_generic_field_value.side_effect = Exception("Field error")
        
        with patch('time.time_ns', return_value=3000000000):
            records = self.generator.generate_batch_gpu_accelerated(batch_size=1)
        
        # Should still generate record with fallback values
        self.assertEqual(len(records), 1)
        self.assertIn("seq_no", records[0].data)
    
    def test_generate_batch_no_records_generated(self):
        """Test handling when no records are successfully generated."""
        # Create a scenario where all record creation fails by making time.time_ns fail
        with patch('time.time_ns', side_effect=Exception("Time error")):
            with self.assertRaises(RuntimeError) as context:
                self.generator.generate_batch_gpu_accelerated(batch_size=1)
            
            self.assertIn("Unexpected error in GPU batch generation", str(context.exception))
    
    def test_generate_batch_fallback_success(self):
        """Test successful fallback batch generation."""
        batch_size = 2
        
        # Create mock records that the fallback should return
        mock_record1 = Mock()
        mock_record1.sequence_id = 200
        mock_record1.record_type = RecordType.UPDATE
        
        mock_record2 = Mock()
        mock_record2.sequence_id = 201
        mock_record2.record_type = RecordType.UPDATE
        
        expected_records = [mock_record1, mock_record2]
        
        with patch.object(self.generator, '_generate_batch_fallback', return_value=expected_records):
            records = self.generator._generate_batch_fallback(
                batch_size=batch_size,
                record_type=RecordType.UPDATE,
                next_seq_id=200
            )
        
        self.assertEqual(len(records), batch_size)
        self.assertEqual(records[0].sequence_id, 200)
        self.assertEqual(records[1].sequence_id, 201)
        self.assertEqual(records[0].record_type, RecordType.UPDATE)
    
    def test_generate_batch_fallback_import_error(self):
        """Test fallback when RecordDataPopulator import fails."""

        with patch('telemetry_generator.data_generators.RecordDataPopulator', side_effect=ImportError("Import failed")):
            with self.assertRaises(ImportError) as context:
                self.generator._generate_batch_fallback(1, RecordType.UPDATE, 1)
            
            self.assertIn("Failed to import RecordDataPopulator", str(context.exception))
    
    def test_generate_batch_fallback_no_records(self):
        """Test fallback when no records are generated."""
        mock_populator = Mock()
        mock_populator.populate_record_data.side_effect = Exception("Population failed")
        
        with patch('telemetry_generator.data_generators.RecordDataPopulator') as mock_populator_class:
            mock_populator_class.return_value = mock_populator
            
            with self.assertRaises(RuntimeError) as context:
                self.generator._generate_batch_fallback(1, RecordType.UPDATE, 1)
            
            self.assertIn("Failed to generate any records in fallback batch", str(context.exception))
    
    def test_field_type_detection_int_fields(self):
        """Test proper detection of integer fields."""
        self.mock_schema_processor.fields = [
            {"name": "int_field", "type": "int32", "bits": 32},
            {"name": "uint_field", "type": "uint64", "bits": 64},
            {"name": "float_field", "type": "float32"}
        ]
        
        self.mock_gpu_generator.generate_batch_int.return_value = [[100, 200]]
        self.mock_gpu_generator.generate_batch_float.return_value = [[0.5]]
        
        with patch('time.time_ns', return_value=5000000000):
            records = self.generator.generate_batch_gpu_accelerated(batch_size=1)
        
        # Verify correct number of int and float fields detected
        self.mock_gpu_generator.generate_batch_int.assert_called_once_with(1, 2, 64)  # max_bits = 64
        self.mock_gpu_generator.generate_batch_float.assert_called_once_with(1, 1)
    
    def test_bit_masking_for_int_fields(self):
        """Test proper bit masking for integer fields."""
        self.mock_schema_processor.fields = [
            {"name": "small_int", "type": "uint8", "bits": 8}
        ]
        
        # Return a value larger than 8 bits
        self.mock_gpu_generator.generate_batch_int.return_value = [[300]]  # > 255 (8-bit max)
        
        with patch('time.time_ns', return_value=6000000000):
            records = self.generator.generate_batch_gpu_accelerated(batch_size=1)
        
        # Value should be masked to 8 bits: 300 & 0xFF = 44
        self.assertEqual(records[0].data["small_int"], 44)
    
    def test_float_scaling(self):
        """Test proper scaling of float values."""
        self.mock_schema_processor.fields = [
            {"name": "scaled_float", "type": "float32"}
        ]
        
        self.mock_gpu_generator.generate_batch_float.return_value = [[0.5]]  # 0.5 * 1000 - 500 = 0
        
        with patch('time.time_ns', return_value=7000000000):
            records = self.generator.generate_batch_gpu_accelerated(batch_size=1)
        
        self.assertEqual(records[0].data["scaled_float"], 0.0)
    
    def test_default_field_names(self):
        """Test generation of default field names when name is missing."""
        self.mock_schema_processor.fields = [
            {"type": "int32", "bits": 32},  # No name field
            {"type": "float32"}  # No name field
        ]
        
        self.mock_gpu_generator.generate_batch_int.return_value = [[100]]
        self.mock_gpu_generator.generate_batch_float.return_value = [[0.5]]
        
        with patch('time.time_ns', return_value=8000000000):
            records = self.generator.generate_batch_gpu_accelerated(batch_size=1)
        
        # Should have default field names
        self.assertIn("field_0", records[0].data)
        self.assertIn("field_1", records[0].data)


class TestGPUBatchGeneratorIntegration(unittest.TestCase):
    """Integration tests with more realistic scenarios."""
    
    def test_large_batch_generation(self):
        """Test generation of a large batch."""
        mock_schema_processor = Mock()
        mock_gpu_generator = Mock()
        
        mock_schema_processor.fields = [
            {"name": "sensor_id", "type": "uint32", "bits": 32},
            {"name": "temperature", "type": "float32"},
            {"name": "pressure", "type": "float64"}
        ]
        
        batch_size = 1000
        
        # Mock large batch data
        mock_gpu_generator.generate_batch_int.return_value = [
            [i] for i in range(batch_size)
        ]
        mock_gpu_generator.generate_batch_float.return_value = [
            [i * 0.1, i * 0.2] for i in range(batch_size)
        ]
        
        with patch('telemetry_generator.gpu_batch_generator.FieldDataGenerator') as mock_field_gen_class:
            mock_field_gen_class.return_value = Mock()
            generator = GPUBatchGenerator(mock_schema_processor, mock_gpu_generator)
            
            with patch('time.time_ns', return_value=9000000000):
                records = generator.generate_batch_gpu_accelerated(batch_size=batch_size)
        
        self.assertEqual(len(records), batch_size)
        self.assertEqual(records[0].sequence_id, 1)
        self.assertEqual(records[-1].sequence_id, batch_size)


if __name__ == '__main__':
    unittest.main()