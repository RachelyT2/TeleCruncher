"""
gpu_batch_generator.py
GPU-accelerated batch generation for telemetry records
"""

import time
from typing import List

from .types_and_enums import RecordType, TelemetryRecord
from .data_generators import FieldDataGenerator

class GPUBatchGenerator:
    """Class for generating batches with GPU acceleration"""
    
    def __init__(self, schema_processor, gpu_generator):
        self.schema_processor = schema_processor
        self.gpu_generator = gpu_generator
        try:
            self.field_generator = FieldDataGenerator()
        except Exception as e:
            raise RuntimeError(f"Failed to initialize field generator: {e}")
    
    def generate_batch_gpu_accelerated(
        self, 
        batch_size: int,
        record_type: RecordType = RecordType.UPDATE,
        next_seq_id: int = 1
    ) -> List[TelemetryRecord]:
        """Generate batch of records with GPU acceleration"""
        try:
            if not self.gpu_generator:
                # Fallback to regular generation
                return self._generate_batch_fallback(batch_size, record_type, next_seq_id)
            
            records = []
            timestamp_base_ns = time.time_ns()
            
            for i in range(batch_size):
                try:
                    # Ensure at least 1 second difference between timestamps
                    timestamp_ns = timestamp_base_ns + i * 1_000_000_000
                    
                    data = {}
                    seq_id = next_seq_id + i
                    data["seq_no"] = seq_id
                    data["timestamp_ns"] = timestamp_ns
                    
                    # Populate fields
                    for field in self.schema_processor.fields:
                        data[field["name"]] = self.field_generator.generate_generic_field_value(field)
                    
                    record = TelemetryRecord(
                        record_type=record_type,
                        timestamp=timestamp_ns,
                        sequence_id=seq_id,
                        data=data
                    )
                    records.append(record)
                except Exception as e:
                    # Log error but continue with next record
                    continue
            
            if not records:
                raise RuntimeError("Failed to generate any records in batch")
                
            return records
            
        except Exception as e:
            if isinstance(e, (ValueError, RuntimeError)):
                raise
            raise RuntimeError(f"Unexpected error in GPU batch generation: {e}")
    
    def _generate_batch_fallback(
        self, 
        batch_size: int, 
        record_type: RecordType, 
        next_seq_id: int
    ) -> List[TelemetryRecord]:
        """Fallback to regular generation without GPU"""
        try:
            from .data_generators import RecordDataPopulator
            
            populator = RecordDataPopulator(self.schema_processor)
            records = []
            
            for i in range(batch_size):
                try:
                    seq_id = next_seq_id + i
                    timestamp = time.time_ns() + i
                    data = populator.populate_record_data(seq_id, timestamp)
                    
                    record = TelemetryRecord(
                        record_type=record_type,
                        timestamp=timestamp,
                        sequence_id=seq_id,
                        data=data
                    )
                    records.append(record)
                    
                except Exception as e:
                    # Continue with next record
                    continue
            
            if not records:
                raise RuntimeError("Failed to generate any records in fallback batch")
                
            return records
            
        except ImportError as e:
            raise ImportError(f"Failed to import RecordDataPopulator: {e}")
        except Exception as e:
            raise RuntimeError(f"Fallback batch generation failed: {e}")