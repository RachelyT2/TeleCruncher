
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
        logger.warning("⚠️  USING MOCK INFLUXDB WRITER")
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