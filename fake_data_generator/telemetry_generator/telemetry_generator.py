
# """
# telemetry_generator.py
# Main class for advanced telemetry data generation - Updated with Fault Injection
# """

# import json
# import math
# import os
# import random
# import time
# import logging
# from typing import Dict, Any, List, Union, Optional, Tuple
# from concurrent.futures import ThreadPoolExecutor, as_completed
# import asyncio

# from .types_and_enums import RecordType, OutputFormat, TelemetryRecord
# from .binary_schema import BinarySchemaProcessor
# from .binary_packer import BinaryRecordPacker
# from .gpu_accelerator import GPUAcceleratedGenerator
# from .data_generators import FaultAwareRecordDataPopulator, RecordDataPopulator
# from .formatters import OutputFormatter
# from .fault_injector import FaultInjector, FaultType, FaultConfig

# class EnhancedTelemetryGeneratorPro:
#     """Advanced version of TelemetryGeneratorPro with  binary schema support and Fault Injection"""

#     def __init__(
#         self,
#         schema_file: str = None,
#         schema_dict: dict = None,
#         types_file: str = None,
#         *,
#         add_sequential_id: bool = False,
#         id_field_name: str = "seq_no",
#         output_dir: str = ".",
#         default_record_type: RecordType = RecordType.UPDATE,
#         enable_gpu: bool = False,
#         enable_fault_injection: bool = False,
#         fault_rate: float = 0.05,
#         fault_config_file: str = None,
#         fault_types: List[str] = None,
#         logger: Optional[logging.Logger] = None
#     ):
#         self.logger = logger or logging.getLogger(__name__)
        
#         # GPU support
#         try:
#             self.gpu_generator = GPUAcceleratedGenerator(enable_gpu) if enable_gpu else None
#         except Exception as e:
#             self.logger.warning(f"Failed to initialize GPU accelerator: {e}")
#             self.gpu_generator = None
        
#         # Schema loading - from file or dict
#         try:
#             if schema_file:
#                 self._load_and_validate_schema(schema_file)
#                 # Look for types file in same directory if not provided
#                 if not types_file:
#                     schema_dir = os.path.dirname(schema_file)
#                     potential_types_file = os.path.join(schema_dir, "types.json")
#                     if os.path.exists(potential_types_file):
#                         types_file = potential_types_file
#                         self.logger.info(f"Found types file: {types_file}")
#             elif schema_dict:
#                 self.schema = schema_dict
#             else:
#                 raise ValueError("Either schema_file or schema_dict must be provided")
#         except Exception as e:
#             self.logger.error(f"Failed to load schema: {e}")
#             raise
        
#         try:
#             self.types_file = types_file
#             self.schema_processor = BinarySchemaProcessor(self.schema, types_file)
#             self.record_packer = BinaryRecordPacker(self.schema_processor)
#             self.formatter = OutputFormatter(self.schema_processor.schema_name)
#         except Exception as e:
#             self.logger.error(f"Failed to initialize schema processor: {e}")
#             raise
        
#         # Basic settings
#         self.output_dir = output_dir
#         self.default_record_type = default_record_type
#         self._next_seq_id = 1
#         self.add_sequential_id = add_sequential_id
#         self.id_field_name = id_field_name
        
#         self.fault_injector = None
#         self.fault_enabled = enable_fault_injection
        
#         if enable_fault_injection:
#             self._setup_fault_injection(fault_rate, fault_config_file, fault_types)
        
#         # Data populator with optional fault injection
#         try:
#             if self.fault_injector:
#                 self.data_populator = FaultAwareRecordDataPopulator(
#                     self.schema_processor, self.fault_injector
#                 )
#             else:
#                 self.data_populator = RecordDataPopulator(self.schema_processor)
#         except Exception as e:
#             self.logger.error(f"Failed to initialize data populator: {e}")
#             raise
        
#         # Logging
#         fault_status = "ENABLED" if self.fault_enabled else "DISABLED"
#         self.logger.info(
#             f"Initialized Enhanced TelemetryGeneratorPro with schema '{self.schema_processor.schema_name}' "
#             f"({self.schema_processor.total_bits} bits, {len(self.schema_processor.fields)} fields) "
#             f"- Fault Injection: {fault_status}"
#         )
        
#         if self.fault_injector:
#             self.logger.info(f"Fault injection rate: {fault_rate:.1%}, Types: {len(self.fault_injector.fault_configs)}")

#     def _load_and_validate_schema(self, schema_file: str):
#         """Load and validate advanced schema"""
#         if not os.path.exists(schema_file):
#             raise FileNotFoundError(f"Schema file {schema_file} not found")
        
#         try:
#             with open(schema_file, "r", encoding='utf-8') as f:
#                 self.schema: Dict[str, Any] = json.load(f)
#         except json.JSONDecodeError as e:
#             raise ValueError(f"Invalid JSON schema: {e}")
#         except Exception as e:
#             raise ValueError(f"Error loading schema file: {e}")

#     def _setup_fault_injection(
#         self, 
#         fault_rate: float, 
#         fault_config_file: str = None, 
#         fault_types: List[str] = None
#     ):
#         """Setup Fault Injection mechanism"""
#         try:
#             if fault_config_file and os.path.exists(fault_config_file):
#                 # Load from configuration file
#                 try:
#                     self.fault_injector = FaultInjector(self.schema_processor, None, fault_rate, self.logger)
#                     self.fault_injector.load_config_from_file(fault_config_file)
#                     self.logger.info(f"Loaded fault configuration from {fault_config_file}")
#                 except Exception as e:
#                     self.logger.error(f"Failed to load fault config from file: {e}")
#                     raise
                    
#             elif fault_types:
#                 # Create configurations based on type list
#                 fault_configs = []
#                 for fault_type_str in fault_types:
#                     try:
#                         fault_type = FaultType(fault_type_str)
#                         config = FaultConfig(
#                             fault_type=fault_type,
#                             probability=fault_rate / len(fault_types),  # Equal distribution
#                             severity="medium"
#                         )
#                         fault_configs.append(config)
#                     except ValueError:
#                         self.logger.warning(f"Unknown fault type: {fault_type_str}")
                
#                 self.fault_injector = FaultInjector(
#                     self.schema_processor, fault_configs, fault_rate, self.logger
#                 )
                
#             else:
#                 # Default - all fault types
#                 self.fault_injector = FaultInjector(
#                     self.schema_processor, None, fault_rate, self.logger
#                 )
            
#         except Exception as e:
#             self.logger.error(f"Failed to setup fault injection: {e}")
#             self.fault_injector = None
#             self.fault_enabled = False

#     def generate_enhanced_record(
#         self, 
#         seq_id: Optional[int] = None, 
#         record_type: RecordType = None,
#         inject_faults: bool = None
#     ) -> Tuple[TelemetryRecord, List[Dict[str, Any]]]:
#         """
#         Generate advanced telemetry record with optional faults
        
#         Returns:
#             Tuple of (record, fault_details)
#         """
#         try:
#             if record_type is None:
#                 record_type = self.default_record_type
            
#             timestamp = time.time_ns()
            
#             if seq_id is None:
#                 seq_id = self._next_seq_id
#                 self._next_seq_id += 1

#             # Determine whether to inject faults
#             if inject_faults is None:
#                 inject_faults = self.fault_enabled

#             # Generate data
#             try:
#                 if isinstance(self.data_populator, FaultAwareRecordDataPopulator):
#                     data, fault_details = self.data_populator.populate_record_data(
#                         seq_id, timestamp, inject_faults
#                     )
#                 else:
#                     # Backwards compatibility
#                     data = self.data_populator.populate_record_data(seq_id, timestamp)
#                     fault_details = []
#             except Exception as e:
#                 self.logger.error(f"Failed to populate record data: {e}")
#                 raise
            
#             record = TelemetryRecord(
#                 record_type=record_type,
#                 timestamp=timestamp,
#                 sequence_id=seq_id,
#                 data=data
#             )
            
#             return record, fault_details
            
#         except Exception as e:
#             self.logger.error(f"Failed to generate enhanced record: {e}")
#             raise

#     def generate_clean_record(
#         self, 
#         seq_id: Optional[int] = None, 
#         record_type: RecordType = None
#     ) -> TelemetryRecord:
#         """Generate clean record without faults"""
#         try:
#             record, _ = self.generate_enhanced_record(seq_id, record_type, inject_faults=False)
#             return record
#         except Exception as e:
#             self.logger.error(f"Failed to generate clean record: {e}")
#             raise

#     def generate_faulty_record(
#         self, 
#         seq_id: Optional[int] = None, 
#         record_type: RecordType = None
#     ) -> Tuple[TelemetryRecord, List[Dict[str, Any]]]:
#         """Generate record with faults (forced)"""
#         if not self.fault_injector:
#             self.logger.warning("Fault injection not enabled, returning clean record")
#             record = self.generate_clean_record(seq_id, record_type)
#             return record, []
        
#         # Regular generation with forced faults
#         try:
#             return self.generate_enhanced_record(seq_id, record_type, inject_faults=True)
#         except Exception as e:
#             self.logger.error(f"Failed to generate faulty record: {e}")
#             raise

#     def pack_record_enhanced(self, record: TelemetryRecord) -> bytes:
#         """Pack advanced record to fixed binary format"""
#         try:
#             return self.record_packer.pack_record(record.data)
#         except Exception as e:
#             self.logger.error(f"Failed to pack record: {e}")
#             raise

#     def format_json(self, record: TelemetryRecord) -> str:
#         """Convert record to JSON format"""
#         try:
#             return self.formatter.format_json(record)
#         except Exception as e:
#             self.logger.error(f"Failed to format record as JSON: {e}")
#             raise

#     def format_ndjson(self, record: TelemetryRecord) -> str:
#         """Format record as NDJSON (single line JSON)"""
#         try:
#             return self.formatter.format_ndjson(record)
#         except Exception as e:
#             self.logger.error(f"Failed to format record as NDJSON: {e}")
#             raise

#     def format_influx_line(self, record: TelemetryRecord, measurement: str = "telemetry") -> str:
#         """Convert record to InfluxDB Line Protocol format"""
#         try:
#             return self.formatter.format_influx_line(record, measurement)
#         except Exception as e:
#             self.logger.error(f"Failed to format record as InfluxDB line: {e}")
#             raise

#     def get_enhanced_schema_info(self) -> Dict[str, Any]:
#         """Detailed information about advanced schema"""
#         try:
#             from .utilities import TelemetryUtilities
#             utilities = TelemetryUtilities(self.schema_processor)
#             return utilities.get_schema_info()
#         except Exception as e:
#             self.logger.error(f"Failed to get schema info: {e}")
#             return {}

#     def get_fault_statistics(self) -> Optional[Dict[str, Any]]:
#         """Get fault statistics"""
#         try:
#             if self.fault_injector:
#                 return self.fault_injector.get_statistics()
#             return None
#         except Exception as e:
#             self.logger.error(f"Failed to get fault statistics: {e}")
#             return None

#     def reset_fault_statistics(self):
#         """Reset fault statistics"""
#         try:
#             if self.fault_injector:
#                 self.fault_injector.reset_statistics()
#         except Exception as e:
#             self.logger.warning(f"Failed to reset fault statistics: {e}")

#     def configure_fault_injection(
#         self,
#         enable: bool = True,
#         fault_rate: float = None,
#         fault_types: List[str] = None,
#         config_file: str = None
#     ):
#         """Dynamic configuration of Fault Injection"""
#         try:
#             if not enable:
#                 self.fault_enabled = False
#                 self.fault_injector = None
#                 # Switch to regular data populator
#                 self.data_populator = RecordDataPopulator(self.schema_processor)
#                 self.logger.info("Fault injection disabled")
#                 return
            
#             # Enable fault injection
#             if fault_rate is None:
#                 fault_rate = 0.05  # 5% default
            
#             self._setup_fault_injection(fault_rate, config_file, fault_types)
            
#             if self.fault_injector:
#                 self.fault_enabled = True
#                 # Switch to data populator with fault injection
#                 self.data_populator = FaultAwareRecordDataPopulator(
#                     self.schema_processor, self.fault_injector
#                 )
#                 self.logger.info("Fault injection enabled")
#             else:
#                 self.logger.error("Failed to enable fault injection")
                
#         except Exception as e:
#             self.logger.error(f"Failed to configure fault injection: {e}")
#             raise

#     def save_fault_config(self, config_file: str):
#         """Save Fault Injection configuration to file"""
#         if not self.fault_injector:
#             raise ValueError("Fault injection not enabled")
        
#         try:
#             self.fault_injector.save_config_to_file(config_file)
#         except Exception as e:
#             self.logger.error(f"Failed to save fault config: {e}")
#             raise

#     def generate_batch_with_faults(
#         self, 
#         batch_size: int,
#         record_type: RecordType = RecordType.UPDATE,
#         fault_ratio: float = None
#     ) -> Tuple[List[TelemetryRecord], List[Dict[str, Any]]]:
#         """
#         Generate batch of records with fault ratio control
        
#         Args:
#             batch_size: Number of records
#             record_type: Type of records
#             fault_ratio: Fault ratio (None = use global settings)
        
#         Returns:
#             Tuple of (records_list, all_fault_details)
#         """
#         try:
#             records = []
#             all_fault_details = []
            
#             for i in range(batch_size):
#                 try:
#                     # Determine whether to inject faults for current record
#                     inject_faults = self.fault_enabled
#                     if fault_ratio is not None:
#                         inject_faults = random.random() < fault_ratio
                    
#                     record, fault_details = self.generate_enhanced_record(
#                         record_type=record_type, 
#                         inject_faults=inject_faults
#                     )
                    
#                     records.append(record)
#                     if fault_details:
#                         for fault in fault_details:
#                             fault['record_index'] = i
#                             fault['record_seq_id'] = record.sequence_id
#                         all_fault_details.extend(fault_details)
                        
#                 except Exception as e:
#                     self.logger.error(f"Failed to generate record {i} in batch: {e}")
#                     continue
            
#             return records, all_fault_details
            
#         except Exception as e:
#             self.logger.error(f"Failed to generate batch: {e}")
#             raise

#     def write_records_enhanced(
#         self,
#         path: str,
#         num_records: int,
#         **kwargs
#     ):
#         """Write records in various formats - delegated to file writer"""
#         try:
#             from .file_writer import TelemetryFileWriter
#             writer = TelemetryFileWriter(self.__class__, self.schema, self.logger, self.types_file)
#             return writer.write_records_enhanced(self, path, num_records, **kwargs)
#         except Exception as e:
#             self.logger.error(f"Failed to write records: {e}")
#             raise

#     def generate_batch_gpu_accelerated(
#         self, 
#         batch_size: int,
#         record_type: RecordType = RecordType.UPDATE
#     ) -> List[TelemetryRecord]:
#         """Generate batch of records with GPU acceleration"""
#         try:
#             from .gpu_batch_generator import GPUBatchGenerator
#             batch_gen = GPUBatchGenerator(self.schema_processor, self.gpu_generator)
            
#             records = batch_gen.generate_batch_gpu_accelerated(
#                 batch_size, record_type, self._next_seq_id
#             )
            
#             self._next_seq_id += batch_size
#             return records
#         except Exception as e:
#             self.logger.error(f"Failed to generate GPU accelerated batch: {e}")
#             raise

#     def generate_multiple_files_enhanced(self, **kwargs) -> List[str]:
#         """Generate multiple files with advanced features"""
#         try:
#             from .file_writer import TelemetryFileWriter
#             writer = TelemetryFileWriter(self.__class__, self.schema, self.logger, self.types_file)
#             return writer.generate_multiple_files_enhanced(self, **kwargs)
#         except Exception as e:
#             self.logger.error(f"Failed to generate multiple files: {e}")
#             raise

#     async def generate_multiple_files_enhanced_async(self, **kwargs) -> List[str]:
#         """Async wrapper for multiple file generation"""
#         try:
#             from .file_writer import TelemetryFileWriter
#             writer = TelemetryFileWriter(self.__class__, self.schema, self.logger, self.types_file)
#             return await writer.generate_multiple_files_enhanced_async(self, **kwargs)
#         except Exception as e:
#             self.logger.error(f"Failed to generate multiple files async: {e}")
#             raise

#     def estimate_storage_requirements(
#         self, 
#         num_records: int, 
#         output_format: OutputFormat = OutputFormat.BINARY,
#         compression_ratio: float = 1.0
#     ) -> Dict[str, Union[int, float, str]]:
#         """Estimate storage requirements"""
#         try:
#             from .utilities import TelemetryUtilities
#             utilities = TelemetryUtilities(self.schema_processor)
#             return utilities.estimate_storage_requirements(
#                 num_records, output_format, compression_ratio
#             )
#         except Exception as e:
#             self.logger.error(f"Failed to estimate storage requirements: {e}")
#             return {}

#     def benchmark_generation_speed(
#         self, 
#         test_records: int = 10000,
#         use_gpu: bool = False,
#         batch_size: int = 1000,
#         with_faults: bool = False
#     ) -> Dict[str, float]:
#         """Benchmark generation speed with/without faults"""
#         try:
#             from .utilities import BenchmarkRunner
            
#             # Save current settings
#             original_fault_enabled = self.fault_enabled
            
#             results = {}
            
#             # Regular test (without faults)
#             if original_fault_enabled:
#                 self.fault_enabled = False
            
#             benchmark = BenchmarkRunner(self, self.gpu_generator)
#             clean_results = benchmark.benchmark_generation_speed(test_records, use_gpu, batch_size)
#             results.update({f"clean_{k}": v for k, v in clean_results.items()})
            
#             # Test with faults (if required)
#             if with_faults and self.fault_injector:
#                 try:
#                     self.fault_enabled = True
#                     faulty_results = benchmark.benchmark_generation_speed(test_records, use_gpu, batch_size)
#                     results.update({f"faulty_{k}": v for k, v in faulty_results.items()})
                    
#                     # Calculate fault injection impact on performance
#                     if "clean_regular_records_per_sec" in results and "faulty_regular_records_per_sec" in results:
#                         performance_impact = (1 - results["faulty_regular_records_per_sec"] / results["clean_regular_records_per_sec"]) * 100
#                         results["fault_injection_overhead_percent"] = round(performance_impact, 2)
#                 except Exception as e:
#                     self.logger.warning(f"Failed to benchmark with faults: {e}")
            
#             # Restore original settings
#             self.fault_enabled = original_fault_enabled
            
#             return results
            
#         except Exception as e:
#             self.logger.error(f"Failed to run benchmark: {e}")
#             return {}

#     # Factory methods for compatibility with old CLI
#     @classmethod
#     def from_cli_params(cls, schema_path: str, types_path: str = None, **kwargs):
#         """Factory method for CLI initialization"""
#         try:
#             from .utilities import FactoryMethods
#             return FactoryMethods.from_cli_params(cls, schema_path, types_path, **kwargs)
#         except Exception as e:
#             logger = kwargs.get('logger', logging.getLogger(__name__))
#             logger.error(f"Failed to create from CLI params: {e}")
#             raise

#     # Context manager support
#     def __enter__(self):
#         """Context manager entry"""
#         return self

#     def __exit__(self, exc_type, exc_val, exc_tb):
#         """Context manager exit - cleanup if needed"""
#         try:
#             if exc_type is not None:
#                 self.logger.error(f"Exception in context manager: {exc_type.__name__}: {exc_val}")
#         except Exception:
#             pass  # Avoid exceptions during cleanup

#     def __repr__(self):
#         """String representation"""
#         try:
#             fault_status = f", Faults: {self.fault_enabled}" if hasattr(self, 'fault_enabled') else ""
#             return (
#                 f"EnhancedTelemetryGeneratorPro("
#                 f"schema='{self.schema_processor.schema_name}', "
#                 f"fields={len(self.schema_processor.fields)}"
#                 f"{fault_status})"
#             )
#         except Exception:
#             return "EnhancedTelemetryGeneratorPro(<error accessing attributes>)"

"""
telemetry_generator.py
Main class for advanced telemetry data generation - Updated with Fault Injection
"""

import json
import math
import os
import random
import time
import logging
from typing import Dict, Any, List, Union, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
import asyncio

from .types_and_enums import RecordType, OutputFormat, TelemetryRecord
from .binary_schema import BinarySchemaProcessor
from .binary_packer import BinaryRecordPacker
from .gpu_accelerator import GPUAcceleratedGenerator
from .data_generators import FaultAwareRecordDataPopulator, RecordDataPopulator
from .formatters import OutputFormatter
from .fault_injector import FaultInjector, FaultType, FaultConfig

class EnhancedTelemetryGeneratorPro:
    """Advanced version of TelemetryGeneratorPro with  binary schema support and Fault Injection"""

    def __init__(
        self,
        schema_file: str = None,
        schema_dict: dict = None,
        types_file: str = None,
        *,
        add_sequential_id: bool = False,
        id_field_name: str = "seq_no",
        output_dir: str = ".",
        default_record_type: RecordType = RecordType.UPDATE,
        enable_gpu: bool = False,
        enable_fault_injection: bool = False,
        fault_rate: float = 0.05,
        fault_config_file: str = None,
        fault_types: List[str] = None,
        logger: Optional[logging.Logger] = None
    ):
        self.logger = logger or logging.getLogger(__name__)
        
        # GPU support
        try:
            self.gpu_generator = GPUAcceleratedGenerator(enable_gpu) if enable_gpu else None
        except Exception as e:
            self.logger.warning(f"Failed to initialize GPU accelerator: {e}")
            self.gpu_generator = None
        
        # Schema loading - from file or dict
        try:
            if schema_file:
                self._load_and_validate_schema(schema_file)
                # Look for types file in same directory if not provided
                if not types_file:
                    schema_dir = os.path.dirname(schema_file)
                    potential_types_file = os.path.join(schema_dir, "types.json")
                    if os.path.exists(potential_types_file):
                        types_file = potential_types_file
                        self.logger.info(f"Found types file: {types_file}")
            elif schema_dict:
                self.schema = schema_dict
            else:
                raise ValueError("Either schema_file or schema_dict must be provided")
        except Exception as e:
            self.logger.error(f"Failed to load schema: {e}")
            raise
        
        try:
            self.types_file = types_file
            self.schema_processor = BinarySchemaProcessor(self.schema, types_file)
            self.binary_packer = BinaryRecordPacker(self.schema_processor)  # Updated name
            self.formatter = OutputFormatter(self.schema_processor.schema_name)
        except Exception as e:
            self.logger.error(f"Failed to initialize schema processor: {e}")
            raise
        
        # Basic settings
        self.output_dir = output_dir
        self.default_record_type = default_record_type
        self._next_seq_id = 1
        self.add_sequential_id = add_sequential_id
        self.id_field_name = id_field_name
        
        self.fault_injector = None
        self.fault_enabled = enable_fault_injection
        
        if enable_fault_injection:
            self._setup_fault_injection(fault_rate, fault_config_file, fault_types)
        
        # Data populator with optional fault injection
        try:
            if self.fault_injector:
                self.data_populator = FaultAwareRecordDataPopulator(
                    self.schema_processor, self.fault_injector
                )
            else:
                self.data_populator = RecordDataPopulator(self.schema_processor)
        except Exception as e:
            self.logger.error(f"Failed to initialize data populator: {e}")
            raise
        
        # Logging
        fault_status = "ENABLED" if self.fault_enabled else "DISABLED"
        self.logger.info(
            f"Initialized Enhanced TelemetryGeneratorPro with schema '{self.schema_processor.schema_name}' "
            f"({self.schema_processor.total_bits} bits, {len(self.schema_processor.fields)} fields) "
            f"- Fault Injection: {fault_status}"
        )
        
        if self.fault_injector:
            self.logger.info(f"Fault injection rate: {fault_rate:.1%}, Types: {len(self.fault_injector.fault_configs)}")

    def _load_and_validate_schema(self, schema_file: str):
        """Load and validate advanced schema"""
        if not os.path.exists(schema_file):
            raise FileNotFoundError(f"Schema file {schema_file} not found")
        
        try:
            with open(schema_file, "r", encoding='utf-8') as f:
                self.schema: Dict[str, Any] = json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON schema: {e}")
        except Exception as e:
            raise ValueError(f"Error loading schema file: {e}")

    def _setup_fault_injection(
        self, 
        fault_rate: float, 
        fault_config_file: str = None, 
        fault_types: List[str] = None
    ):
        """Setup Fault Injection mechanism"""
        try:
            if fault_config_file and os.path.exists(fault_config_file):
                # Load from configuration file
                try:
                    self.fault_injector = FaultInjector(self.schema_processor, None, fault_rate, self.logger)
                    self.fault_injector.load_config_from_file(fault_config_file)
                    self.logger.info(f"Loaded fault configuration from {fault_config_file}")
                except Exception as e:
                    self.logger.error(f"Failed to load fault config from file: {e}")
                    raise
                    
            elif fault_types:
                # Create configurations based on type list
                fault_configs = []
                for fault_type_str in fault_types:
                    try:
                        fault_type = FaultType(fault_type_str)
                        config = FaultConfig(
                            fault_type=fault_type,
                            probability=fault_rate / len(fault_types),  # Equal distribution
                            severity="medium"
                        )
                        fault_configs.append(config)
                    except ValueError:
                        self.logger.warning(f"Unknown fault type: {fault_type_str}")
                
                self.fault_injector = FaultInjector(
                    self.schema_processor, fault_configs, fault_rate, self.logger
                )
                
            else:
                # Default - all fault types
                self.fault_injector = FaultInjector(
                    self.schema_processor, None, fault_rate, self.logger
                )
            
        except Exception as e:
            self.logger.error(f"Failed to setup fault injection: {e}")
            self.fault_injector = None
            self.fault_enabled = False

    def generate_enhanced_record(
        self, 
        seq_id: Optional[int] = None, 
        record_type: RecordType = None,
        inject_faults: bool = None
    ) -> Tuple[TelemetryRecord, List[Dict[str, Any]]]:
        """
        Generate advanced telemetry record with optional faults
        
        Returns:
            Tuple of (record, fault_details)
        """
        try:
            if record_type is None:
                record_type = self.default_record_type
            
            timestamp = time.time_ns()
            
            if seq_id is None:
                seq_id = self._next_seq_id
                self._next_seq_id += 1

            # Determine whether to inject faults
            if inject_faults is None:
                inject_faults = self.fault_enabled

            # Generate data - SIMPLIFIED: Both populators now return tuple
            try:
                data, fault_details = self.data_populator.populate_record_data(
                    seq_id, timestamp, inject_faults
                )
                        
            except Exception as e:
                self.logger.error(f"Failed to populate record data: {e}")
                raise
            
            record = TelemetryRecord(
                record_type=record_type,
                timestamp=timestamp,
                sequence_id=seq_id,
                data=data
            )
            
            return record, fault_details
            
        except Exception as e:
            self.logger.error(f"Failed to generate enhanced record: {e}")
            raise

    def generate_clean_record(
        self, 
        seq_id: Optional[int] = None, 
        record_type: RecordType = None
    ) -> TelemetryRecord:
        """Generate clean record without faults"""
        try:
            record, _ = self.generate_enhanced_record(seq_id, record_type, inject_faults=False)
            return record
        except Exception as e:
            self.logger.error(f"Failed to generate clean record: {e}")
            raise

    def generate_faulty_record(
        self, 
        seq_id: Optional[int] = None, 
        record_type: RecordType = None
    ) -> Tuple[TelemetryRecord, List[Dict[str, Any]]]:
        """Generate record with faults (forced)"""
        if not self.fault_injector:
            self.logger.warning("Fault injection not enabled, returning clean record")
            record = self.generate_clean_record(seq_id, record_type)
            return record, []
        
        # Regular generation with forced faults
        try:
            return self.generate_enhanced_record(seq_id, record_type, inject_faults=True)
        except Exception as e:
            self.logger.error(f"Failed to generate faulty record: {e}")
            raise

    def pack_record_enhanced(self, record: TelemetryRecord) -> bytes:
        """Pack advanced record to fixed binary format"""
        try:
            return self.binary_packer.pack_record(record.data)
        except Exception as e:
            self.logger.error(f"Failed to pack record: {e}")
            raise

    def format_json(self, record: TelemetryRecord) -> str:
        """Convert record to JSON format"""
        try:
            return self.formatter.format_json(record)
        except Exception as e:
            self.logger.error(f"Failed to format record as JSON: {e}")
            raise

    def format_ndjson(self, record: TelemetryRecord) -> str:
        """Format record as NDJSON (single line JSON)"""
        try:
            return self.formatter.format_ndjson(record)
        except Exception as e:
            self.logger.error(f"Failed to format record as NDJSON: {e}")
            raise

    def format_influx_line(self, record: TelemetryRecord, measurement: str = "telemetry") -> str:
        """Convert record to InfluxDB Line Protocol format"""
        try:
            return self.formatter.format_influx_line(record, measurement)
        except Exception as e:
            self.logger.error(f"Failed to format record as InfluxDB line: {e}")
            raise

    def get_enhanced_schema_info(self) -> Dict[str, Any]:
        """Detailed information about advanced schema"""
        try:
            from .utilities import TelemetryUtilities
            utilities = TelemetryUtilities(self.schema_processor)
            return utilities.get_schema_info()
        except Exception as e:
            self.logger.error(f"Failed to get schema info: {e}")
            return {}

    def get_fault_statistics(self) -> Optional[Dict[str, Any]]:
        """Get fault statistics"""
        try:
            if self.fault_injector:
                return self.fault_injector.get_statistics()
            return None
        except Exception as e:
            self.logger.error(f"Failed to get fault statistics: {e}")
            return None

    def reset_fault_statistics(self):
        """Reset fault statistics"""
        try:
            if self.fault_injector:
                self.fault_injector.reset_statistics()
        except Exception as e:
            self.logger.warning(f"Failed to reset fault statistics: {e}")

    def configure_fault_injection(
        self,
        enable: bool = True,
        fault_rate: float = None,
        fault_types: List[str] = None,
        config_file: str = None
    ):
        """Dynamic configuration of Fault Injection"""
        try:
            if not enable:
                self.fault_enabled = False
                self.fault_injector = None
                # Switch to regular data populator
                self.data_populator = RecordDataPopulator(self.schema_processor)
                self.logger.info("Fault injection disabled")
                return
            
            # Enable fault injection
            if fault_rate is None:
                fault_rate = 0.05  # 5% default
            
            self._setup_fault_injection(fault_rate, config_file, fault_types)
            
            if self.fault_injector:
                self.fault_enabled = True
                # Switch to data populator with fault injection
                self.data_populator = FaultAwareRecordDataPopulator(
                    self.schema_processor, self.fault_injector
                )
                self.logger.info("Fault injection enabled")
            else:
                self.logger.error("Failed to enable fault injection")
                
        except Exception as e:
            self.logger.error(f"Failed to configure fault injection: {e}")
            raise

    def save_fault_config(self, config_file: str):
        """Save Fault Injection configuration to file"""
        if not self.fault_injector:
            raise ValueError("Fault injection not enabled")
        
        try:
            self.fault_injector.save_config_to_file(config_file)
        except Exception as e:
            self.logger.error(f"Failed to save fault config: {e}")
            raise

    def generate_batch_with_faults(
        self, 
        batch_size: int,
        record_type: RecordType = RecordType.UPDATE,
        fault_ratio: float = None
    ) -> Tuple[List[TelemetryRecord], List[Dict[str, Any]]]:
        """
        Generate batch of records with fault ratio control
        
        Args:
            batch_size: Number of records
            record_type: Type of records
            fault_ratio: Fault ratio (None = use global settings)
        
        Returns:
            Tuple of (records_list, all_fault_details)
        """
        try:
            records = []
            all_fault_details = []
            
            for i in range(batch_size):
                try:
                    # Determine whether to inject faults for current record
                    inject_faults = self.fault_enabled
                    if fault_ratio is not None:
                        inject_faults = random.random() < fault_ratio
                    
                    record, fault_details = self.generate_enhanced_record(
                        record_type=record_type, 
                        inject_faults=inject_faults
                    )
                    
                    records.append(record)
                    if fault_details:
                        for fault in fault_details:
                            fault['record_index'] = i
                            fault['record_seq_id'] = record.sequence_id
                        all_fault_details.extend(fault_details)
                        
                except Exception as e:
                    self.logger.error(f"Failed to generate record {i} in batch: {e}")
                    continue
            
            return records, all_fault_details
            
        except Exception as e:
            self.logger.error(f"Failed to generate batch: {e}")
            raise

    def write_records_enhanced(
        self,
        path: str,
        num_records: int,
        **kwargs
    ):
        """Write records in various formats - delegated to file writer"""
        try:
            from .file_writer import TelemetryFileWriter
            writer = TelemetryFileWriter(self.__class__, self.schema, self.logger, self.types_file)
            return writer.write_records_enhanced(self, path, num_records, **kwargs)
        except Exception as e:
            self.logger.error(f"Failed to write records: {e}")
            raise

    def generate_batch_gpu_accelerated(
        self, 
        batch_size: int,
        record_type: RecordType = RecordType.UPDATE
    ) -> List[TelemetryRecord]:
        """Generate batch of records with GPU acceleration"""
        try:
            from .gpu_batch_generator import GPUBatchGenerator
            batch_gen = GPUBatchGenerator(self.schema_processor, self.gpu_generator)
            
            records = batch_gen.generate_batch_gpu_accelerated(
                batch_size, record_type, self._next_seq_id
            )
            
            self._next_seq_id += batch_size
            return records
        except Exception as e:
            self.logger.error(f"Failed to generate GPU accelerated batch: {e}")
            raise

    def generate_multiple_files_enhanced(self, **kwargs) -> List[str]:
        """Generate multiple files with advanced features"""
        try:
            from .file_writer import TelemetryFileWriter
            writer = TelemetryFileWriter(self.__class__, self.schema, self.logger, self.types_file)
            return writer.generate_multiple_files_enhanced(self, **kwargs)
        except Exception as e:
            self.logger.error(f"Failed to generate multiple files: {e}")
            raise

    async def generate_multiple_files_enhanced_async(self, **kwargs) -> List[str]:
        """Async wrapper for multiple file generation"""
        try:
            from .file_writer import TelemetryFileWriter
            writer = TelemetryFileWriter(self.__class__, self.schema, self.logger, self.types_file)
            return await writer.generate_multiple_files_enhanced_async(self, **kwargs)
        except Exception as e:
            self.logger.error(f"Failed to generate multiple files async: {e}")
            raise

    def estimate_storage_requirements(
        self, 
        num_records: int, 
        output_format: OutputFormat = OutputFormat.BINARY,
        compression_ratio: float = 1.0
    ) -> Dict[str, Union[int, float, str]]:
        """Estimate storage requirements"""
        try:
            from .utilities import TelemetryUtilities
            utilities = TelemetryUtilities(self.schema_processor)
            return utilities.estimate_storage_requirements(
                num_records, output_format, compression_ratio
            )
        except Exception as e:
            self.logger.error(f"Failed to estimate storage requirements: {e}")
            return {}

    def benchmark_generation_speed(
        self, 
        test_records: int = 10000,
        use_gpu: bool = False,
        batch_size: int = 1000,
        with_faults: bool = False
    ) -> Dict[str, float]:
        """Benchmark generation speed with/without faults"""
        try:
            from .utilities import BenchmarkRunner
            
            # Save current settings
            original_fault_enabled = self.fault_enabled
            
            results = {}
            
            # Regular test (without faults)
            if original_fault_enabled:
                self.fault_enabled = False
            
            benchmark = BenchmarkRunner(self, self.gpu_generator)
            clean_results = benchmark.benchmark_generation_speed(test_records, use_gpu, batch_size)
            results.update({f"clean_{k}": v for k, v in clean_results.items()})
            
            # Test with faults (if required)
            if with_faults and self.fault_injector:
                try:
                    self.fault_enabled = True
                    faulty_results = benchmark.benchmark_generation_speed(test_records, use_gpu, batch_size)
                    results.update({f"faulty_{k}": v for k, v in faulty_results.items()})
                    
                    # Calculate fault injection impact on performance
                    if "clean_regular_records_per_sec" in results and "faulty_regular_records_per_sec" in results:
                        performance_impact = (1 - results["faulty_regular_records_per_sec"] / results["clean_regular_records_per_sec"]) * 100
                        results["fault_injection_overhead_percent"] = round(performance_impact, 2)
                except Exception as e:
                    self.logger.warning(f"Failed to benchmark with faults: {e}")
            
            # Restore original settings
            self.fault_enabled = original_fault_enabled
            
            return results
            
        except Exception as e:
            self.logger.error(f"Failed to run benchmark: {e}")
            return {}

    # Factory methods for compatibility with old CLI
    @classmethod
    def from_cli_params(cls, schema_path: str, types_path: str = None, **kwargs):
        """Factory method for CLI initialization"""
        try:
            from .utilities import FactoryMethods
            return FactoryMethods.from_cli_params(cls, schema_path, types_path, **kwargs)
        except Exception as e:
            logger = kwargs.get('logger', logging.getLogger(__name__))
            logger.error(f"Failed to create from CLI params: {e}")
            raise

    # Context manager support
    def __enter__(self):
        """Context manager entry"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - cleanup if needed"""
        try:
            if exc_type is not None:
                self.logger.error(f"Exception in context manager: {exc_type.__name__}: {exc_val}")
        except Exception:
            pass  # Avoid exceptions during cleanup

    def __repr__(self):
        """String representation"""
        try:
            fault_status = f", Faults: {self.fault_enabled}" if hasattr(self, 'fault_enabled') else ""
            return (
                f"EnhancedTelemetryGeneratorPro("
                f"schema='{self.schema_processor.schema_name}', "
                f"fields={len(self.schema_processor.fields)}"
                f"{fault_status})"
            )
        except Exception:
            return "EnhancedTelemetryGeneratorPro(<error accessing attributes>)"