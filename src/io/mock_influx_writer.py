# """
# Mock InfluxDB Writer - for testing without real database connection
# Simulates InfluxDB writes with performance tracking
# """

# import logging
# from typing import Dict, Any, List, Optional
# import time

# logger = logging.getLogger(__name__)


# class InfluxWriterLP:
#     """
#     Mock InfluxDB writer - no real DB connection needed.
#     Simulates all InfluxDB operations for testing and development.
#     """
    
#     def __init__(self, *args, **kwargs):
#         """Initialize mock writer with statistics tracking"""
#         self.buffer = []
#         self.total_writes = 0
#         self.total_points = 0
#         self.failed_writes = 0
#         self.start_time = time.time()
        
#         # Log initialization
#         logger.warning("=" * 70)
#         logger.warning("⚠️  USING MOCK INFLUXDB WRITER")
#         logger.warning("   No real database writes!")
#         logger.warning("   All data will be stored in memory only")
#         logger.warning("=" * 70)
    
#     def write(
#         self,
#         measurement: str,
#         fields: Dict[str, Any],
#         tags: Optional[Dict[str, Any]] = None,
#         timestamp: Optional[int] = None,
#         schema_id: Optional[int] = None
#     ) -> bool:
#         """
#         Mock single record write.
        
#         Args:
#             measurement: Table/measurement name
#             fields: Field data
#             tags: Optional tags
#             timestamp: Optional timestamp
#             schema_id: Optional schema identifier
        
#         Returns:
#             True (always succeeds in mock)
#         """
#         # Store in buffer
#         self.buffer.append({
#             'measurement': measurement,
#             'fields': fields,
#             'tags': tags or {},
#             'timestamp': timestamp,
#             'schema_id': schema_id
#         })
        
#         self.total_writes += 1
#         self.total_points += 1
        
#         # Log every 100 records
#         if self.total_points % 100 == 0:
#             elapsed = time.time() - self.start_time
#             rate = self.total_points / elapsed if elapsed > 0 else 0
#             logger.info(f"📝 MOCK: {self.total_points} records | {rate:.1f}/sec")
        
#         return True
    
#     def write_batch(
#         self,
#         measurement: str,
#         records: List[Dict[str, Any]],
#         tags_list: Optional[List[Dict[str, Any]]] = None,
#         timestamps: Optional[List[int]] = None,
#         schema_ids: Optional[List[int]] = None
#     ) -> int:
#         """
#         Mock batch write for a single measurement.
        
#         Args:
#             measurement: Table/measurement name
#             records: List of field dictionaries
#             tags_list: Optional list of tags (one per record)
#             timestamps: Optional list of timestamps
#             schema_ids: Optional list of schema IDs
        
#         Returns:
#             Number of records written
#         """
#         if not records:
#             logger.warning("write_batch called with empty records list")
#             return 0
        
#         count = 0
#         for i, fields in enumerate(records):
#             tags = tags_list[i] if tags_list and i < len(tags_list) else None
#             timestamp = timestamps[i] if timestamps and i < len(timestamps) else None
#             schema_id = schema_ids[i] if schema_ids and i < len(schema_ids) else None
            
#             self.write(measurement, fields, tags, timestamp, schema_id)
#             count += 1
        
#         logger.debug(f"📦 MOCK BATCH: {count} records to '{measurement}'")
#         return count
    
#     def write_batch_multi_measurement(
#         self,
#         records_by_measurement: Dict[str, List[Dict[str, Any]]],
#         tags_by_measurement: Optional[Dict[str, List[Dict[str, Any]]]] = None,
#         schema_ids_by_measurement: Optional[Dict[str, List[int]]] = None
#     ) -> Dict[str, int]:
#         """
#         Mock batch write for multiple measurements.
        
#         Args:
#             records_by_measurement: Dict mapping measurement names to record lists
#             tags_by_measurement: Optional dict mapping measurement names to tag lists
#             schema_ids_by_measurement: Optional dict mapping measurement names to schema ID lists
        
#         Returns:
#             Dict mapping measurement names to number of records written
        
#         Example:
#             records = {
#                 "temperature": [{"temp": 20}, {"temp": 21}],
#                 "pressure": [{"press": 1013}]
#             }
#             schema_ids = {
#                 "temperature": [1, 1],
#                 "pressure": [2]
#             }
#             counts = writer.write_batch_multi_measurement(records, schema_ids_by_measurement=schema_ids)
#         """
#         if not records_by_measurement:
#             logger.warning("write_batch_multi_measurement called with empty dict")
#             return {}
        
#         results = {}
#         total_records = 0
        
#         for measurement, records in records_by_measurement.items():
#             if not records:
#                 results[measurement] = 0
#                 continue
            
#             # Get corresponding tags and schema_ids
#             tags_list = (
#                 tags_by_measurement.get(measurement)
#                 if tags_by_measurement
#                 else None
#             )
#             schema_ids = (
#                 schema_ids_by_measurement.get(measurement)
#                 if schema_ids_by_measurement
#                 else None
#             )
            
#             # Write batch for this measurement
#             count = self.write_batch(
#                 measurement,
#                 records,
#                 tags_list=tags_list,
#                 schema_ids=schema_ids
#             )
            
#             results[measurement] = count
#             total_records += count
        
#         logger.info(
#             f"✅ MOCK MULTI-BATCH: {total_records} records across "
#             f"{len(results)} measurements"
#         )
        
#         return results
    
#     def flush_remaining(self):
#         """
#         Mock flush operation.
#         Logs statistics and clears buffer.
#         """
#         elapsed = time.time() - self.start_time
#         rate = self.total_points / elapsed if elapsed > 0 else 0
        
#         logger.info("=" * 70)
#         logger.info("🚽 MOCK FLUSH")
#         logger.info(f"   Total records: {self.total_points}")
#         logger.info(f"   Total time: {elapsed:.2f}s")
#         logger.info(f"   Average rate: {rate:.1f} records/sec")
#         logger.info(f"   Buffer size before flush: {len(self.buffer)}")
#         logger.info("=" * 70)
        
#         # Clear buffer (simulate flush)
#         self.buffer.clear()
    
#     def get_stats(self) -> Dict[str, Any]:
#         """
#         Get write statistics.
        
#         Returns:
#             Dict with statistics:
#             - total_writes: Number of write operations
#             - total_points: Total data points written
#             - failed_writes: Number of failed writes (always 0 for mock)
#             - success_rate: Success percentage (always 100 for mock)
#             - buffer_size: Current buffer size
#             - elapsed_time: Time since initialization
#             - throughput: Records per second
#         """
#         elapsed = time.time() - self.start_time
#         throughput = self.total_points / elapsed if elapsed > 0 else 0
        
#         return {
#             "total_writes": self.total_writes,
#             "total_points": self.total_points,
#             "failed_writes": self.failed_writes,
#             "success_rate": 100.0,  # Mock always succeeds
#             "buffer_size": len(self.buffer),
#             "elapsed_time": elapsed,
#             "throughput": throughput
#         }
    
#     def stop(self):
#         """
#         Stop the mock writer and flush remaining data.
#         """
#         logger.info("🛑 Stopping mock InfluxDB writer...")
#         self.flush_remaining()
        
#         stats = self.get_stats()
#         logger.info(f"Final stats: {stats['total_points']} points in {stats['elapsed_time']:.2f}s")
    
#     def close(self):
#         """Alias for stop() - for compatibility"""
#         self.stop()
    
#     def __enter__(self):
#         """Context manager entry"""
#         return self
    
#     def __exit__(self, exc_type, exc_val, exc_tb):
#         """Context manager exit"""
#         self.stop()
    
#     def __repr__(self):
#         """String representation"""
#         return (
#             f"<MockInfluxWriterLP points={self.total_points} "
#             f"buffer_size={len(self.buffer)}>"
#         )


# # Alias for backward compatibility
# MockInfluxWriterLP = InfluxWriterLP


# if __name__ == "__main__":
#     # Simple test
#     print("Testing Mock InfluxDB Writer...")
    
#     writer = InfluxWriterLP()
    
#     # Test single write
#     writer.write("test", {"value": 123}, schema_id=1)
    
#     # Test batch write
#     records = [{"value": i} for i in range(100)]
#     schema_ids = [1] * 100
#     writer.write_batch("test_batch", records, schema_ids=schema_ids)
    
#     # Test multi-measurement batch
#     multi_records = {
#         "temperature": [{"temp": 20 + i} for i in range(50)],
#         "pressure": [{"press": 1000 + i} for i in range(50)]
#     }
#     multi_schema_ids = {
#         "temperature": [1] * 50,
#         "pressure": [2] * 50
#     }
#     results = writer.write_batch_multi_measurement(
#         multi_records,
#         schema_ids_by_measurement=multi_schema_ids
#     )
    
#     print(f"\nResults: {results}")
#     print(f"Stats: {writer.get_stats()}")
    
#     writer.stop()
#     print("\n✅ Test completed!")
import logging
from typing import Dict, Any
import time

logger = logging.getLogger(__name__)


class InfluxWriterLP:
    """Mock InfluxDB writer - no real DB connection needed"""
    
    def __init__(self, *args, **kwargs):
        self.buffer = []
        self.total_writes = 0
        self.start_time = time.time()
        
        logger.warning("=" * 70)
        logger.warning("⚠️⚠️⚠️⚠️⚠️⚠️⚠️⚠️⚠️⚠️⚠️⚠️⚠️⚠️⚠️⚠️⚠️⚠️⚠️⚠️⚠️  USING MOCK INFLUXDB WRITER")
        logger.warning("   No real database writes!")
        logger.warning("=" * 70)
    
    def write(self, table_name: str, record: Dict[str, Any], schema_id: int = None):
        self.buffer.append({'table': table_name, 'schema_id': schema_id, 'record': record})
        self.total_writes += 1
        
        if self.total_writes % 100 == 0:
            elapsed = time.time() - self.start_time
            rate = self.total_writes / elapsed if elapsed > 0 else 0
            logger.info(f"📝 MOCK: {self.total_writes} records | {rate:.1f}/sec")
    def write_batch(self, table_name: str, records: list, schema_ids: list = None):
        """Batch write for single table"""
        for i, record in enumerate(records):
            schema_id = schema_ids[i] if schema_ids and i < len(schema_ids) else None
            self.write(table_name, record, schema_id)
        return len(records)
    
    def write_batch_multi_measurement(
        self,
        records_by_measurement: dict,
        schema_ids_by_measurement: dict = None
    ):
        """Batch write for multiple tables"""
        results = {}
        for table_name, records in records_by_measurement.items():
            schema_ids = schema_ids_by_measurement.get(table_name) if schema_ids_by_measurement else None
            count = self.write_batch(table_name, records, schema_ids)
            results[table_name] = count
        return results
    
    def flush_remaining(self):
        elapsed = time.time() - self.start_time
        rate = self.total_writes / elapsed if elapsed > 0 else 0
        logger.info(f"🚽 MOCK FLUSH: {self.total_writes} records | {rate:.1f}/sec")
        self.buffer.clear()