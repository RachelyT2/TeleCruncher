import sys
import os
import asyncio
import grpc
from time import time_ns
from inspect import isfunction
import time
from typing import List, Dict, Any, Iterable
from multiprocessing import cpu_count
from dotenv import load_dotenv
from copy import deepcopy

# Set base directory and include it in sys.path
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)

# Load environment variables from .env
load_dotenv(os.path.join(BASE_DIR, "configs", ".env"))

from src.telemetry.codec import TelemetryCodec, DecodeResult
from src.telemetry.schema_loader import SCHEMA_ROUTES
from src.telemetry.aggregator import TelemetryAggregator
from src.telemetry.redis_tag_stats import RedisTagStats
from src.telemetry.zero_sequence_compressor import ZeroSequenceCompressor

import protos.telemetry_ingest_pb2 as pb2
import protos.telemetry_ingest_pb2_grpc as pb2_grpc
from src.io.influx_writer import InfluxWriterLP
from src.utils.logging_config import setup_logging
from inspect import isfunction

logger = setup_logging()
from src.utils.redis_client import test_connection



class TelemetryIngestServicer(pb2_grpc.TelemetryIngestServicer):
    """
    High-performance telemetry ingest servicer.
    
    Handles streaming telemetry data with batch processing and
    comprehensive performance monitoring.
    """
    
    def __init__(self, schema_path: str = None, batch_size: int = None, smart_threshold: int = None):
        self.schema_path = schema_path or os.path.join(BASE_DIR, "src", "schemas", "schema", "telemetry.schema.json")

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

        self.db = InfluxWriterLP()
        self.codec = TelemetryCodec(schema_path=self.schema_path)
        self.aggregator = TelemetryAggregator(self.db)  # preserve aggregator behavior

        # Initialize performance metrics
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

    def _normalize_compressed_values(self, compressed) -> List[Dict[str, Any]]:
        """
        Normalize output from ZeroSequenceCompressor to a list of dicts:
        - None -> returns empty list
        - single dict -> returns as a list containing that dict
        - iterable of dicts -> ensures all elements are dicts
        - unsupported type -> logs warning and returns empty list
        """
        if compressed is None:
            return []
        if isinstance(compressed, dict):
            return [compressed]
        if isinstance(compressed, Iterable):
            out = []
            for it in compressed:
                if isinstance(it, dict):
                    out.append(it)
                else:
                    logger.warning(f"zero_compressor returned non-dict item: {type(it)} - ignoring")
            return out
        logger.warning(f"zero_compressor returned unsupported type: {type(compressed)}")
        return []

    def _process_batch(self, payloads: List[bytes]) -> int:
        if not payloads:
            return 0

        batch_start = time.time()
        self.batch_count += 1

        logger.info("=" * 70)
        logger.info(f"📦 BATCH #{self.batch_count} - Processing {len(payloads)} packets")

        # Decode
        decode_start = time.time()
        results: List[DecodeResult] = self.codec.decode_packets_batch(payloads)
        decode_time = time.time() - decode_start
        self.total_decode_time += decode_time
        logger.info(f"⏱️  DECODE: {decode_time*1000:.2f} ms | "
                    f"Avg per packet: {(decode_time/len(payloads))*1000:.3f} ms")

        # Convert
        convert_start = time.time()
        records_by_table: Dict[str, List[Dict[str, Any]]] = {}
        schema_ids_by_table: Dict[str, List[int]] = {}
        successful_count = 0

        for result in results:
            if not result.ok:
                continue

            schema_id = result.data.get("_schema_id")
            route = SCHEMA_ROUTES.get(schema_id)
            if not route:
                continue

            data_to_convert = {k: v for k, v in result.data.items() if k != "_schema_id"}
            try:
                # Convert packet using codec
                record, table_name = self.codec.convert(
                    source_schema_path=route["source_schema_path"],
                    target_schema_path=route["target_schema_path"],
                    data=data_to_convert,
                )
            except Exception:
                continue

            if "timestamp_ns" not in record:
                record["timestamp_ns"] = int(time_ns())

            # Make a copy to prevent mutation
            rec_copy = deepcopy(record)

            if table_name not in records_by_table:
                records_by_table[table_name] = []
                schema_ids_by_table[table_name] = []

            records_by_table[table_name].append(rec_copy)
            schema_ids_by_table[table_name].append(schema_id)
            successful_count += 1

        convert_time = time.time() - convert_start
        self.total_convert_time += convert_time
        logger.info(f"⏱️  CONVERT: {convert_time*1000:.2f} ms | "
                    f"Avg per packet: {(convert_time/successful_count if successful_count > 0 else 0)*1000:.3f} ms | "
                    f"Success rate: {(successful_count/len(payloads)*100):.1f}%")

        # DB Write + Redis + Aggregator with ZeroSequenceCompressor
        for table_name, records in records_by_table.items():
            schema_ids = schema_ids_by_table.get(table_name, [])

            for i, record in enumerate(records):
                schema_id = schema_ids[i] if i < len(schema_ids) else None
                record['_table_name'] = table_name
                record['_schema_id'] = schema_id
                source_id = f"{record.get('device_id_ascii')}_{record.get('metric_id')}"

                compressed_values = self.zero_compressor.filter(source_id, record)
                for val in compressed_values:
                    val_table_name = val.pop('_table_name', table_name)
                    val_schema_id = val.pop('_schema_id', schema_id)
                    record_copy = val.copy()

                    try:
                        self.db.write(val_table_name, record_copy, schema_id=val_schema_id)
                        received_count += 1
                        RedisTagStats.update_tag_frequencies(val_schema_id, record_copy)

                        agg_table_name = f"{val_table_name}_agg"
                        agg_record = record_copy.copy()
                        self.aggregator.add_record(agg_table_name, agg_record, val_schema_id)
                    except Exception:
                        continue

        batch_total_time = time.time() - batch_start
        self.total_processing_time += batch_total_time
        self.total_packets_processed += len(payloads)

        # Log batch summary
        logger.info(
            f"Batch {self.batch_count} finished: payloads={len(payloads)}, "
            f"converted={successful_count}, convert_failures={convert_failures}, written={received_count}, db_failures={db_write_failures}, "
            f"decode_time={self.total_decode_time:.3f}s, convert_time={self.total_convert_time:.3f}s, batch_time={batch_total_time:.3f}s"
        )

        logger.info("─" * 70)
        logger.info(f"📊 BATCH SUMMARY:")
        logger.info(f"   Total time: {batch_total_time*1000:.2f} ms")
        logger.info(f"   Avg per packet: {(batch_total_time/len(payloads))*1000:.2f} ms")
        logger.info(f"   Throughput: {len(payloads)/batch_total_time:.0f} packets/sec")
        logger.info(f"   Success: {successful_count}/{len(payloads)} ({(successful_count/len(payloads)*100):.1f}%)")
        logger.info(f"   Time breakdown:")
        logger.info(f"     - Decode:  {(decode_time/batch_total_time*100):5.1f}% ({decode_time*1000:.2f} ms)")
        logger.info(f"     - Convert: {(convert_time/batch_total_time*100):5.1f}% ({convert_time*1000:.2f} ms)")
        logger.info(f"     - DB Write:{(db_write_time/batch_total_time*100):5.1f}% ({db_write_time*1000:.2f} ms)")
        logger.info("=" * 70)

        return successful_count
    async def IngestStream(self, request_iterator, context):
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
            await context.abort(grpc.StatusCode.INTERNAL, f"Server error: {e}")
            return

        # Process remaining batch
        if batch_buffer:
            count = self._process_batch(batch_buffer)
            received_count += count

        # Flush zero sequences
        try:
            flushed_records = self.zero_compressor.flush_all()
            for val in flushed_records:
                table_name = val.pop('_table_name', None)
                schema_id = val.pop('_schema_id', None)
                if not table_name:
                    continue
                record_copy = val.copy()
                self.db.write(table_name, record_copy, schema_id=schema_id)
                received_count += 1
                RedisTagStats.update_tag_frequencies(schema_id, record_copy)
                self.aggregator.add_record(f"{table_name}_agg", record_copy, schema_id)
        except Exception:
            pass

        self.db.flush_remaining()
        return pb2.IngestResponse(received_count=received_count)


async def serve(schema_path: str = None, batch_size: int = None, smart_threshold: int = None):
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
    await server.start()
    logger.info("✅ gRPC server is ready to accept connections")
    
    await server.wait_for_termination()


if __name__ == "__main__":
    SCHEMA_PATH = os.path.join(BASE_DIR, "src", "schemas", "schema", "telemetry.schema.json")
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