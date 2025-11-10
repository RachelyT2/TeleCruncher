
import sys
import os
import asyncio
import grpc
from time import time_ns
from inspect import isfunction
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)

from src.telemetry import convert, decode_packet
import protos.telemetry_ingest_pb2 as pb2
import protos.telemetry_ingest_pb2_grpc as pb2_grpc
from src.io.influx_writer import InfluxWriterLP
from src.utils.logging_config import setup_logging
from src.telemetry.codec import TelemetryCodec
from src.telemetry.schema_loader import SCHEMA_ROUTES
from src.telemetry.aggregator import TelemetryAggregator
from src.utils.redis_client import test_connection
from src.telemetry.redis_tag_stats import RedisTagStats
from src.telemetry.zero_sequence_compressor import ZeroSequenceCompressor
from typing import Dict, Any, Tuple, Optional

logger = setup_logging()

class TelemetryIngestServicer(pb2_grpc.TelemetryIngestServicer):
    def __init__(self, schema_path: str = None):
        self.schema_path = schema_path or os.path.join(
            BASE_DIR, "src", "schemas", "schema", "telemetry.schema.json"
        )

        self.db = InfluxWriterLP()
        self.aggregator = TelemetryAggregator(self.db)
        self.codec = TelemetryCodec(schema_path=self.schema_path)
        self.zero_compressor = ZeroSequenceCompressor()
 
    async def IngestStream(self, request_iterator, context):
        received_count = 0

        try:
            async for chunk in request_iterator:
                payload = chunk.payload
                if not payload:
                    continue

                logger.info("Telemetry data received")
                result = self.codec.decode_packet_with_schema_id(payload)

                if not result.ok:
                    logger.warning(f"Invalid packet: {result.error}")
                    continue

                schema_id = result.data.get("_schema_id")
                route = SCHEMA_ROUTES.get(schema_id)
                if not route:
                    logger.error(f"No route found for schema_id={schema_id}")
                    continue

                data_to_convert = result.data.copy()
                data_to_convert.pop("_schema_id", None)

                record, table_name = convert(
                    source_schema_path=route["source_schema_path"],
                    target_schema_path=route["target_schema_path"],
                    data=data_to_convert,
                )

                if "timestamp_ns" not in record:
                    record["timestamp_ns"] = int(time_ns())


                record['_table_name'] = table_name
                record['_schema_id'] = schema_id

                source_id = f"{record.get('device_id_ascii')}_{record.get('metric_id')}"
                compressed_values = self.zero_compressor.filter(source_id, record)

                for val in compressed_values:
                     
                    # Extract metadata
                    val_table_name = val.pop('_table_name', table_name)
                    val_schema_id = val.pop('_schema_id', schema_id)
                    
                    record_copy = val.copy()

                    try:
                        self.db.write(val_table_name, record_copy, schema_id=val_schema_id)
                        received_count += 1
                        RedisTagStats.update_tag_frequencies(val_schema_id, record_copy)

                        agg_table_name = f"{val_table_name}_agg"
                        try:
                            agg_record = record_copy.copy()
                            self.aggregator.add_record(agg_table_name, agg_record, val_schema_id)
                            logger.debug(f"Added record to aggregator for {agg_table_name}")
                        except Exception as agg_err:
                            logger.warning(f"Aggregator add_record failed: {agg_err}")=======


                    except Exception as db_err:
                        logger.error(f"Failed to write to DB: {db_err}")

        except grpc.RpcError as e:
            logger.warning(f"gRPC error: {e}")
        except Exception as e:
            logger.error(f"Server error: {e}")
            await context.abort(grpc.StatusCode.INTERNAL, f"Server error: {e}")
        finally:
            # Flush of open sequences
            try:
                logger.info("Flushing remaining zero sequences...")
                flushed_records = self.zero_compressor.flush_all()
                
                for val in flushed_records:
                     
                    table_name = val.pop('_table_name', None)
                    schema_id = val.pop('_schema_id', None)
                    
                    if not table_name:
                        logger.warning("Missing table_name in flushed record")
                        continue
                    
                    record_copy = val.copy()
                    
                    try:
                        self.db.write(table_name, record_copy, schema_id=schema_id)
                        received_count += 1
                        RedisTagStats.update_tag_frequencies(schema_id, record_copy)
                        
                        agg_table_name = f"{table_name}_agg"
                        try:
                            agg_record = record_copy.copy()
                            self.aggregator.add_record(agg_table_name, agg_record, schema_id)
                        except Exception as agg_err:
                            logger.warning(f"Aggregator add_record failed: {agg_err}")
                            
                    except Exception as db_err:
                        logger.error(f"Failed to write flushed record to DB: {db_err}")
                
                logger.info(f"Flushed {len(flushed_records)} records")
                
            except Exception as flush_err:
                logger.error(f"Error during flush_all: {flush_err}")
            
            self.db.flush_remaining()
        
        return pb2.IngestResponse(received_count=received_count)


async def serve(schema_path: str = None):
    server = grpc.aio.server()
    pb2_grpc.add_TelemetryIngestServicer_to_server(
        TelemetryIngestServicer(schema_path), server
    )

    listen_addr = "[::]:50053"
    server.add_insecure_port(listen_addr)

    logger.info(f"gRPC server is running on {listen_addr}")

    await server.start()
    await server.wait_for_termination()


if __name__ == "__main__":
    SCHEMA_PATH = os.path.join(BASE_DIR, "src", "schemas", "schema", "telemetry.schema.json")
    asyncio.run(serve(SCHEMA_PATH))

