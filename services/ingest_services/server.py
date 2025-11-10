"""
Telemetry Ingest Server - Optimized Version
===========================================
High-performance gRPC server for telemetry data ingestion.

Key Features:
- Batch processing with auto-tuned batch sizes
- Smart multiprocessing (single-thread vs parallel)
- Comprehensive performance metrics
- Mock InfluxDB support for testing
- Detailed timing breakdowns
"""

import sys
import os
import asyncio
import grpc
from time import time_ns
from inspect import isfunction
import time
from typing import List, Dict, Any
from multiprocessing import cpu_count
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)
load_dotenv(os.path.join(BASE_DIR, "configs", ".env"))
from src.telemetry import convert, decode_packet
import protos.telemetry_ingest_pb2 as pb2
import protos.telemetry_ingest_pb2_grpc as pb2_grpc
from src.io.influx_writer import InfluxWriterLP
from src.utils.logging_config import setup_logging
from src.telemetry.codec import TelemetryCodec, DecodeResult
from src.telemetry.schema_loader import SCHEMA_ROUTES
from src.telemetry.aggregator import TelemetryAggregator
from src.telemetry.redis_tag_stats import RedisTagStats
logger = setup_logging()
from src.utils.redis_client import test_connection



class TelemetryIngestServicer(pb2_grpc.TelemetryIngestServicer):
    """
    High-performance telemetry ingest servicer.
    
    Handles streaming telemetry data with batch processing and
    comprehensive performance monitoring.
    """
    
    def __init__(self, schema_path: str = None, batch_size: int = None, smart_threshold: int = None):
        """
        Initialize the telemetry ingest servicer.
        
        Args:
            schema_path: Path to the telemetry schema file
            batch_size: Number of packets to collect before processing (auto-detected if None)
            smart_threshold: Threshold for smart_decode to use multiprocessing (auto-detected if None)
        """
        self.schema_path = schema_path or os.path.join(
            BASE_DIR, "src", "schemas", "schema", "telemetry.schema.json"
        )
        
        # Auto-detect optimal batch size based on CPU cores
        self.cores = cpu_count()
        
        if batch_size is None:
            if self.cores >= 16:
                batch_size = 500
            elif self.cores >= 8:
                batch_size = 300
            elif self.cores >= 4:
                batch_size = 200
            else:
                batch_size = 100
        
        # Auto-detect optimal threshold for multiprocessing
        if smart_threshold is None:
            if self.cores >= 8:
                smart_threshold = 50
            elif self.cores >= 4:
                smart_threshold = 100
            else:
                smart_threshold = 200
        
        self.batch_size = batch_size
        self.smart_threshold = smart_threshold
        
        # Initialize database writer (Mock or Real)
        USE_MOCK_INFLUX = os.getenv("USE_MOCK_INFLUX", "true").lower() == "true"
        if USE_MOCK_INFLUX:
            logger.warning("=" * 70)
            logger.warning("🔧 USING MOCK INFLUXDB WRITER")
            logger.warning("   No real database writes will occur!")
            logger.warning("   Set USE_MOCK_INFLUX=false to use real DB")
            logger.warning("=" * 70)
            from src.io.mock_influx_writer import InfluxWriterLP
        else:
            logger.info("🔌 Using REAL InfluxDB Writer")
            from src.io.influx_writer import InfluxWriterLP
        
        self.db = InfluxWriterLP()
        self.codec = TelemetryCodec(schema_path=self.schema_path)
        self.aggregator = TelemetryAggregator(self.db)  # preserve aggregator behavior

        # Performance metrics
        self.total_packets_processed = 0
        self.total_decode_time = 0.0
        self.total_convert_time = 0.0
        self.total_db_write_time = 0.0
        self.total_processing_time = 0.0
        self.batch_count = 0
        
        # Log configuration
        logger.info("=" * 70)
        logger.info("TELEMETRY INGEST SERVER - CONFIGURATION")
        logger.info("=" * 70)
        logger.info(f"CPU Cores detected: {self.cores}")
        logger.info(f"Batch size: {self.batch_size} packets")
        logger.info(f"Smart decode threshold: {self.smart_threshold}")
        logger.info(f"Multiprocessing: {'ENABLED' if self.cores >= 2 else 'DISABLED'}")
        logger.info(f"Schema path: {self.schema_path}")
        logger.info("=" * 70)

    def _process_batch(self, payloads: List[bytes]) -> int:
        """
        Process a batch of telemetry packets with detailed timing measurements.
        
        Args:
            payloads: List of raw packet bytes
        
        Returns:
            Number of successfully processed packets
        """
        if not payloads:
            return 0
        
        batch_start = time.time()
        self.batch_count += 1
        
        logger.info("=" * 70)
        logger.info(f"📦 BATCH #{self.batch_count} - Processing {len(payloads)} packets")
        
        # ===== STEP 1: DECODE =====
        # decode_start = time.time()
        # results: List[DecodeResult] = TelemetryCodec.smart_decode(
        #     payloads, 
        #     threshold=self.smart_threshold
        # )
        # decode_time = time.time() - decode_start
        decode_start = time.time()
        try:
            results: List[DecodeResult] = self.codec.decode_packets_batch(payloads)
        except Exception:
            # fallback to per-packet decode to be safe
            results = [self.codec.decode_packet_with_schema_id(p) for p in payloads]
        
        decode_time = time.time() - decode_start
        self.total_decode_time += decode_time
        logger.info(f"⏱️  DECODE: {decode_time*1000:.2f} ms | "
                   f"Avg per packet: {(decode_time/len(payloads))*1000:.3f} ms")

        # ===== STEP 2: CONVERT =====
        convert_start = time.time()
        records_by_table: Dict[str, List[Dict[str, Any]]] = {}
        schema_ids_by_table: Dict[str, List[int]] = {}
        successful_count = 0
        failed_count = 0

        for result in results:
            if not result.ok:
                logger.debug(f"Invalid packet: {result.error}")
                failed_count += 1
                continue

            schema_id = result.data.get("_schema_id")
            route = SCHEMA_ROUTES.get(schema_id)
            if not route:
                logger.error(f"No route found for schema_id={schema_id}")
                failed_count += 1
                continue

            data_to_convert = {k: v for k, v in result.data.items() if k != "_schema_id"}
            try:
                                # record, table_name = TelemetryCodec.convert(
                record, table_name = self.codec.convert(

                    source_schema_path=route["source_schema_path"],
                    target_schema_path=route["target_schema_path"],
                    data=data_to_convert,
                )
            except Exception as conv_err:
                logger.error(f"Conversion error for schema_id={schema_id}: {conv_err}")
                failed_count += 1
                continue

            if "timestamp_ns" not in record:
                record["timestamp_ns"] = int(time_ns())

            if table_name not in records_by_table:
                records_by_table[table_name] = []
                schema_ids_by_table[table_name] = []
            
            records_by_table[table_name].append(record)
            schema_ids_by_table[table_name].append(schema_id)
            successful_count += 1
        
        convert_time = time.time() - convert_start
        self.total_convert_time += convert_time
        logger.info(f"⏱️  CONVERT: {convert_time*1000:.2f} ms | "
                   f"Avg per packet: {(convert_time/successful_count if successful_count > 0 else 0)*1000:.3f} ms | "
                   f"Success rate: {(successful_count/len(payloads)*100):.1f}%")

        # ===== STEP 3: DATABASE WRITE =====
        db_write_start = time.time()
        total_written = 0

        # Optimized batch write
        if hasattr(self.db, 'write_batch_multi_measurement'):
            # New optimized API
            write_results = self.db.write_batch_multi_measurement(
                records_by_measurement=records_by_table,
                schema_ids_by_measurement=schema_ids_by_table
            )
            
            for table_name, count in write_results.items():
                logger.debug(f"Buffered {count} records to '{table_name}'")
                total_written += count
        
        else:
            # Fallback to single-table batch writes
            logger.debug("Using fallback batch write method")
            
            for table_name, records in records_by_table.items():
                schema_ids = schema_ids_by_table.get(table_name, [])
                if hasattr(self.db, 'write_batch'):
                    count = self.db.write_batch(table_name, records, schema_ids=schema_ids)
                    total_written += count
                else:
                    # Final fallback - individual writes
                    for i, record in enumerate(records):
                        schema_id = schema_ids[i] if i < len(schema_ids) else None
                        self.db.write(table_name, record, schema_id=schema_id)
                        total_written += 1
        
        db_write_time = time.time() - db_write_start
        self.total_db_write_time += db_write_time
        
        logger.info(f"⏱️  DB WRITE: {db_write_time*1000:.2f} ms | "
                   f"Avg per packet: {(db_write_time/total_written if total_written > 0 else 0)*1000:.3f} ms | "
                   f"Written: {total_written}/{successful_count}")


        for table_name, records in records_by_table.items():
            schema_ids = schema_ids_by_table.get(table_name, [])
            for i, record in enumerate(records):
                schema_id = schema_ids[i] if i < len(schema_ids) else None
                # Update Redis tag stats (preserve old flow)
                try:
                    RedisTagStats.update_tag_frequencies(schema_id, record)
                except Exception as e:
                    logger.warning(f"RedisTagStats update failed: {e}")

                # Add to aggregator (preserve old flow)
                try:
                    agg_table_name = f"{table_name}_agg"
                    agg_record = {k: v for k, v in record.items() if not isfunction(v)}
                    self.aggregator.add_record(agg_table_name, agg_record, schema_id)
                except Exception as agg_err:
                    logger.warning(f"Aggregator add_record failed: {agg_err}")




        # ===== BATCH SUMMARY =====
        batch_total_time = time.time() - batch_start
        self.total_processing_time += batch_total_time
        self.total_packets_processed += len(payloads)
        
        logger.info("─" * 70)
        logger.info(f"📊 BATCH SUMMARY:")
        logger.info(f"   Total time: {batch_total_time*1000:.2f} ms")
        logger.info(f"   Avg per packet: {(batch_total_time/len(payloads))*1000:.2f} ms")
        logger.info(f"   Throughput: {len(payloads)/batch_total_time:.0f} packets/sec")
        logger.info(f"   Success: {successful_count}/{len(payloads)} ({(successful_count/len(payloads)*100):.1f}%)")
        # Time breakdown
        logger.info(f"   Time breakdown:")
        logger.info(f"     - Decode:  {(decode_time/batch_total_time*100):5.1f}% ({decode_time*1000:.2f} ms)")
        logger.info(f"     - Convert: {(convert_time/batch_total_time*100):5.1f}% ({convert_time*1000:.2f} ms)")
        logger.info(f"     - DB Write:{(db_write_time/batch_total_time*100):5.1f}% ({db_write_time*1000:.2f} ms)")
        logger.info("=" * 70)
        
        return successful_count

    async def IngestStream(self, request_iterator, context):
        """
        Handle streaming telemetry data ingestion.
        
        Args:
            request_iterator: Async iterator of incoming packet chunks
            context: gRPC context
            
        Returns:
            IngestResponse with total number of received packets
        """
        received_count = 0
        batch_buffer: List[bytes] = []
        stream_start_time = time.time()
        logger.info("🔌 New stream connection established")

        try:
            async for chunk in request_iterator:
                payload = chunk.payload
                if not payload:
                    continue

                batch_buffer.append(payload)

                if len(batch_buffer) >= self.batch_size:
                    count = self._process_batch(batch_buffer)
                    received_count += count
                    batch_buffer = []

        except grpc.RpcError as e:
            logger.warning(f"gRPC error during stream: {e.code()} - {e.details()}")
        except Exception as e:
            logger.error(f"Unexpected server error: {e}", exc_info=True)
            await context.abort(grpc.StatusCode.INTERNAL, f"Server error: {e}")
            return

        # Process remaining packets
        if batch_buffer:
            logger.info(f"Processing final batch of {len(batch_buffer)} packets")
            count = self._process_batch(batch_buffer)
            received_count += count

        # Flush database
        try:
            flush_start = time.time()
            self.db.flush_remaining()
            flush_time = time.time() - flush_start
            logger.info(f"Database flush completed in {flush_time*1000:.2f} ms")
        except Exception as flush_err:
            logger.error(f"Error flushing database: {flush_err}")

        # ===== STREAM SUMMARY =====
        stream_total_time = time.time() - stream_start_time
        logger.info("")
        logger.info("=" * 70)
        logger.info("🏁 STREAM COMPLETED - FINAL STATISTICS")
        logger.info("=" * 70)
        logger.info(f"Total packets processed: {received_count}")
        logger.info(f"Total batches: {self.batch_count}")
        logger.info(f"Total stream time: {stream_total_time:.2f} seconds")
        logger.info(f"Overall throughput: {received_count/stream_total_time:.0f} packets/sec")
        logger.info("")
        logger.info(f"Average times per packet:")
        logger.info(f"  - Decode:  {(self.total_decode_time/self.total_packets_processed if self.total_packets_processed > 0 else 0)*1000:.3f} ms")
        logger.info(f"  - Convert: {(self.total_convert_time/self.total_packets_processed if self.total_packets_processed > 0 else 0)*1000:.3f} ms")
        logger.info(f"  - DB Write:{(self.total_db_write_time/self.total_packets_processed if self.total_packets_processed > 0 else 0)*1000:.3f} ms")
        logger.info(f"  - Total:   {(self.total_processing_time/self.total_packets_processed if self.total_packets_processed > 0 else 0)*1000:.3f} ms")
        logger.info("")
        logger.info(f"Total time breakdown:")
        if self.total_processing_time > 0:
            logger.info(f"  - Decode:  {(self.total_decode_time/self.total_processing_time*100):5.1f}% ({self.total_decode_time:.2f}s)")
            logger.info(f"  - Convert: {(self.total_convert_time/self.total_processing_time*100):5.1f}% ({self.total_convert_time:.2f}s)")
            logger.info(f"  - DB Write:{(self.total_db_write_time/self.total_processing_time*100):5.1f}% ({self.total_db_write_time:.2f}s)")
        logger.info("=" * 70)
        
        return pb2.IngestResponse(received_count=received_count)


async def serve(schema_path: str = None, batch_size: int = None, smart_threshold: int = None):
    """
    Start the gRPC server.
    
    Args:
        schema_path: Path to telemetry schema
        batch_size: Batch size for processing (auto-detected if None)
        smart_threshold: Threshold for multiprocessing (auto-detected if None)
    """
    server = grpc.aio.server()
    pb2_grpc.add_TelemetryIngestServicer_to_server(
        TelemetryIngestServicer(
            schema_path=schema_path,
            batch_size=batch_size,
            smart_threshold=smart_threshold
        ),
        server
    )

    listen_addr = "[::]:50051"
    server.add_insecure_port(listen_addr)

    logger.info(f"🚀 gRPC server starting on {listen_addr}")

    await server.start()
    logger.info("✅ gRPC server is ready to accept connections")
    
    await server.wait_for_termination()


if __name__ == "__main__":
    # Configuration
    SCHEMA_PATH = os.path.join(
        BASE_DIR, "src", "schemas", "schema", "telemetry.schema.json"
    )
    
    # Optimized settings
    # BATCH_SIZE = 500
    # SMART_THRESHOLD = 50
    # Use multiprocessing for batches > 400 packets
    BATCH_SIZE = int(os.getenv("BATCH_SIZE", "500"))
    SMART_THRESHOLD = int(os.getenv("SMART_THRESHOLD", "50"))
    # Run the server
    try:
        asyncio.run(serve(
            schema_path=SCHEMA_PATH,
            batch_size=BATCH_SIZE,
            smart_threshold=SMART_THRESHOLD
        ))
    except KeyboardInterrupt:
        logger.info("Server stopped by user (Ctrl+C)")
    except Exception as e:
        logger.error(f"Server failed to start: {e}", exc_info=True)