# import sys
# import os
# import async io
# import grpc
# BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
# sys.path.append(BASE_DIR)
# from src.telemetry import convert, decode_packet
# import protos.telemetry_ingest_pb2 as pb2
# import protos.telemetry_ingest_pb2_grpc as pb2_grpc
# from src.io.influx_writer import InfluxWriterLP
# from src.utils.logging_config import setup_logging
# from src.telemetry.codec import TelemetryCodec
# from src.telemetry.schema_loader import SCHEMA_ROUTES
# logger = setup_logging()

# class TelemetryIngestServicer(pb2_grpc.TelemetryIngestServicer):
#     def __init__(self, schema_path: str = None):
#         self.schema_path = schema_path or os.path.join(
#             BASE_DIR, "src", "schemas","schema", "telemetry.schema.json"
#         )
#         print(f"self.schema_path: {self.schema_path}")
#         self.db = InfluxWriterLP()
#         self.codec = TelemetryCodec(schema_path=self.schema_path)

#     async def IngestStream(self, request_iterator, context):
#         received_count = 0

#         try:
#             async for chunk in request_iterator:
#                 payload = chunk.payload
#                 if not payload:
#                     continue

#                 logger.info("Telemetry data received")
#                 result = self.codec.decode_packet_with_schema_id(payload)

#                 if not result.ok:
#                     logger.warning(f"Invalid packet: {result.error}")
#                     continue

#                 schema_id = result.data.get("_schema_id")
#                 route = SCHEMA_ROUTES.get(schema_id)

#                 if not route:
#                     logger.error(f"No route found for schema_id={schema_id}")
#                     continue

#                 data_to_convert = result.data.copy()
#                 data_to_convert.pop("_schema_id", None)

#                 record, table_name = convert(
#                     source_schema_path=route["source_schema_path"],
#                     target_schema_path=route["target_schema_path"],
#                     data=data_to_convert,
#                 )

#                 try:
#                     self.db.write(table_name, record, schema_id=schema_id)
#                     received_count += 1

#                 except Exception as db_err:
#                     logger.error(f"Failed to write to DB: {db_err}")

#         except grpc.RpcError as e:
#             logger.warning(f"gRPC error: {e}")
#             return

#         except Exception as e:
#             logger.error(f"Server error: {e}")
#             await context.abort(grpc.StatusCode.INTERNAL, f"Server error: {e}")
#             return

#         self.db.flush_remaining()

#         return pb2.IngestResponse(received_count=received_count)


# async def serve(schema_path: str = None):
#     server = grpc.aio.server()
#     pb2_grpc.add_TelemetryIngestServicer_to_server(
#         TelemetryIngestServicer(schema_path), server
#     )

#     listen_addr = "[::]:50051"
#     server.add_insecure_port(listen_addr)

#     logger.info(f"gRPC server is running on {listen_addr}")

#     await server.start()
#     await server.wait_for_termination()


# if __name__ == "__main__":
#     SCHEMA_PATH = os.path.join(BASE_DIR, "src", "schemas","schema", "telemetry.schema.json")
#     asyncio.run(serve(SCHEMA_PATH))
# 2.
# import sys
# import os
# import asyncio
# import grpc
# from typing import List, Dict, Any
# from multiprocessing import cpu_count

# BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
# sys.path.append(BASE_DIR)

# from src.telemetry import convert, decode_packet
# import protos.telemetry_ingest_pb2 as pb2
# import protos.telemetry_ingest_pb2_grpc as pb2_grpc
# from src.io.influx_writer import InfluxWriterLP
# from src.utils.logging_config import setup_logging
# from src.telemetry.codec import TelemetryCodec, DecodeResult
# from src.telemetry.schema_loader import SCHEMA_ROUTES

# logger = setup_logging()


# class TelemetryIngestServicer(pb2_grpc.TelemetryIngestServicer):
#     def __init__(self, schema_path: str = None, batch_size: int = None, smart_threshold: int = None):
#         """
#         Initialize the telemetry ingest servicer.
        
#         Args:
#             schema_path: Path to the telemetry schema file
#             batch_size: Number of packets to collect before processing (auto-detected if None)
#             smart_threshold: Threshold for smart_decode to use multiprocessing (default: 100)
#         """
#         self.schema_path = schema_path or os.path.join(
#             BASE_DIR, "src", "schemas", "schema", "telemetry.schema.json"
#         )
        
#         # Auto-detect optimal batch size based on CPU cores
#         self.cores = cpu_count()
        
#         if batch_size is None:
#             if self.cores >= 16:
#                 batch_size = 500
#             elif self.cores >= 8:
#                 batch_size = 300
#             elif self.cores >= 4:
#                 batch_size = 200
#             else:
#                 batch_size = 100
        
#         # Auto-detect optimal threshold for multiprocessing
#         if smart_threshold is None:
#             if self.cores >= 8:
#                 smart_threshold = 50   # Use multiprocessing almost always
#             elif self.cores >= 4:
#                 smart_threshold = 100  # Balanced
#             else:
#                 smart_threshold = 200  # Use multiprocessing only for large batches
        
#         self.batch_size = batch_size
#         self.smart_threshold = smart_threshold
        
#         # Initialize database writer and codec
#         self.db = InfluxWriterLP()
#         self.codec = TelemetryCodec(schema_path=self.schema_path)
        
#         # Log configuration
#         logger.info("=" * 70)
#         logger.info("TELEMETRY INGEST SERVER - CONFIGURATION")
#         logger.info("=" * 70)
#         logger.info(f"CPU Cores detected: {self.cores}")
#         logger.info(f"Batch size: {self.batch_size} packets")
#         logger.info(f"Smart decode threshold: {self.smart_threshold}")
#         logger.info(f"Multiprocessing: {'ENABLED' if self.cores >= 2 else 'DISABLED'}")
#         logger.info(f"Schema path: {self.schema_path}")
#         logger.info("=" * 70)

   
#     def _process_batch(self, payloads: List[bytes]) -> int:
#         """
#         Process a batch of telemetry packets.
#         """
#         if not payloads:
#             return 0

#         logger.info(f"Processing batch of {len(payloads)} packets")
        
#         # ===== הוסיפי מדידת זמן כאן =====
#         import time
#         start_time = time.time()
        
#         # Decode all packets
#         results: List[DecodeResult] = TelemetryCodec.smart_decode(
#             payloads, 
#             threshold=self.smart_threshold
#         )
        
#         decode_time = time.time() - start_time
#         logger.info(f"⏱️  Decode completed in {decode_time*1000:.2f} ms ({len(payloads)} packets)")
        
#         # ===== מדידת זמן להמרה =====
#         convert_start = time.time()
        
#         records_by_table: Dict[str, List[Dict[str, Any]]] = {}
#         successful_count = 0
#         failed_count = 0

#         for result in results:
#             if not result.ok:
#                 logger.warning(f"Invalid packet: {result.error}")
#                 failed_count += 1
#                 continue

#             schema_id = result.data.get("_schema_id")
#             route = SCHEMA_ROUTES.get(schema_id)

#             if not route:
#                 logger.error(f"No route found for schema_id={schema_id}")
#                 failed_count += 1
#                 continue

#             data_to_convert = result.data.copy()
#             data_to_convert.pop("_schema_id", None)

#             try:
#                 record, table_name = convert(
#                     source_schema_path=route["source_schema_path"],
#                     target_schema_path=route["target_schema_path"],
#                     data=data_to_convert,
#                 )
#             except Exception as conv_err:
#                 logger.error(f"Conversion error for schema_id={schema_id}: {conv_err}")
#                 failed_count += 1
#                 continue

#             record["_schema_id"] = schema_id

#             if table_name not in records_by_table:
#                 records_by_table[table_name] = []
            
#             records_by_table[table_name].append(record)
#             successful_count += 1
        
#         convert_time = time.time() - convert_start
#         logger.info(f"⏱️  Convert completed in {convert_time*1000:.2f} ms ({successful_count} records)")
        
#         # ===== מדידת זמן לכתיבה ל-DB =====
#         db_write_start = time.time()
        
#         for table_name, records in records_by_table.items():
#             try:
#                 logger.info(f"Writing {len(records)} records to table '{table_name}'")
                
#                 for record in records:
#                     schema_id = record.pop("_schema_id", None)
#                     self.db.write(table_name, record, schema_id=schema_id)
                
#                 logger.debug(f"Successfully queued {len(records)} records for '{table_name}'")
                
#             except Exception as db_err:
#                 logger.error(f"Failed to write batch to table '{table_name}': {db_err}")
#                 continue
        
#         db_write_time = time.time() - db_write_start
#         logger.info(f"⏱️  DB write completed in {db_write_time*1000:.2f} ms")
        
#         # ===== סיכום כולל =====
#         total_time = time.time() - start_time
#         logger.info(
#             f"📊 Batch summary: {successful_count} successful, {failed_count} failed | "
#             f"Total time: {total_time*1000:.2f} ms | "
#             f"Avg per packet: {(total_time/len(payloads))*1000:.2f} ms"
#         )

#         if failed_count > 0:
#             logger.warning(
#                 f"Batch complete: {successful_count} successful, {failed_count} failed"
#             )
#         else:
#             logger.info(f"Batch complete: {successful_count} packets processed successfully")

#         return successful_count
#     async def IngestStream(self, request_iterator, context):
#         """
#         Handle streaming telemetry data ingestion.
        
#         Args:
#             request_iterator: Async iterator of incoming packet chunks
#             context: gRPC context
            
#         Returns:
#             IngestResponse with total number of received packets
#         """
#         received_count = 0
#         batch_buffer: List[bytes] = []
        
#         logger.info("New stream connection established")

#         try:
#             async for chunk in request_iterator:
#                 payload = chunk.payload
                
#                 # Skip empty payloads
#                 if not payload:
#                     logger.debug("Received empty payload, skipping")
#                     continue

#                 # Add packet to buffer
#                 batch_buffer.append(payload)
#                 logger.debug(f"Buffered packet ({len(batch_buffer)}/{self.batch_size})")

#                 # Process batch when buffer is full
#                 if len(batch_buffer) >= self.batch_size:
#                     logger.info(f"Buffer full, processing batch of {len(batch_buffer)} packets")
#                     count = self._process_batch(batch_buffer)
#                     received_count += count
                    
#                     # Clear buffer for next batch
#                     batch_buffer = []
#                     logger.debug("Buffer cleared, ready for next batch")

#         except grpc.RpcError as e:
#             logger.warning(f"gRPC error during stream: {e.code()} - {e.details()}")
#             # Don't abort on gRPC errors, just return what we have
            
#         except Exception as e:
#             logger.error(f"Unexpected server error: {e}", exc_info=True)
#             await context.abort(grpc.StatusCode.INTERNAL, f"Server error: {e}")
#             return

#         # Process remaining packets in buffer
#         if batch_buffer:
#             logger.info(f"Processing final batch of {len(batch_buffer)} packets")
#             count = self._process_batch(batch_buffer)
#             received_count += count
#             logger.debug("Final batch processed")

#         # Flush any remaining buffered writes to database
#         try:
#             self.db.flush_remaining()
#             logger.info("Database flush completed")
#         except Exception as flush_err:
#             logger.error(f"Error flushing database: {flush_err}")

#         # Log stream completion
#         logger.info("=" * 70)
#         logger.info(f"STREAM COMPLETED - Total packets processed: {received_count}")
#         logger.info("=" * 70)
        
#         return pb2.IngestResponse(received_count=received_count)


# async def serve(schema_path: str = None, batch_size: int = None, smart_threshold: int = None):
#     """
#     Start the gRPC server.
    
#     Args:
#         schema_path: Path to telemetry schema
#         batch_size: Batch size for processing (auto-detected if None)
#         smart_threshold: Threshold for multiprocessing (auto-detected if None)
#     """
#     server = grpc.aio.server()
#     pb2_grpc.add_TelemetryIngestServicer_to_server(
#         TelemetryIngestServicer(
#             schema_path=schema_path,
#             batch_size=batch_size,
#             smart_threshold=smart_threshold
#         ),
#         server
#     )

#     listen_addr = "[::]:50051"
#     server.add_insecure_port(listen_addr)

#     logger.info(f"🚀 gRPC server starting on {listen_addr}")

#     await server.start()
#     logger.info("✅ gRPC server is ready to accept connections")
    
#     await server.wait_for_termination()


# if __name__ == "__main__":
#     # Configuration
#     SCHEMA_PATH = os.path.join(
#         BASE_DIR, "src", "schemas", "schema", "telemetry.schema.json"
#     )
    
#     # Set to None for auto-detection based on CPU cores
#     # Or set manually for fine-tuning:
#     # BATCH_SIZE = 200        # Number of packets per batch
#     # SMART_THRESHOLD = 100   # Packets threshold for multiprocessing
    
#     BATCH_SIZE = None         # Auto-detect
#     SMART_THRESHOLD = None    # Auto-detect
    
#     # Run the server
#     try:
#         asyncio.run(serve(
#             schema_path=SCHEMA_PATH,
#             batch_size=BATCH_SIZE,
#             smart_threshold=SMART_THRESHOLD
#         ))
#     except KeyboardInterrupt:
#         logger.info("Server stopped by user (Ctrl+C)")
#     except Exception as e:
#         logger.error(f"Server failed to start: {e}", exc_info=True)
#3.
# import sys
# import os
# import asyncio
# import grpc
# import time
# from typing import List, Dict, Any
# from multiprocessing import cpu_count

# BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
# sys.path.append(BASE_DIR)

# from src.telemetry import convert, decode_packet
# import protos.telemetry_ingest_pb2 as pb2
# import protos.telemetry_ingest_pb2_grpc as pb2_grpc
# from src.io.influx_writer import InfluxWriterLP
# from src.utils.logging_config import setup_logging
# from src.telemetry.codec import TelemetryCodec, DecodeResult
# from src.telemetry.schema_loader import SCHEMA_ROUTES

# logger = setup_logging()


# class TelemetryIngestServicer(pb2_grpc.TelemetryIngestServicer):
#     def __init__(self, schema_path: str = None, batch_size: int = None, smart_threshold: int = None):
#         """
#         Initialize the telemetry ingest servicer.
#         """
#         self.schema_path = schema_path or os.path.join(
#             BASE_DIR, "src", "schemas", "schema", "telemetry.schema.json"
#         )
        
#         # Auto-detect optimal batch size based on CPU cores
#         self.cores = cpu_count()
        
#         if batch_size is None:
#             if self.cores >= 16:
#                 batch_size = 500
#             elif self.cores >= 8:
#                 batch_size = 300
#             elif self.cores >= 4:
#                 batch_size = 200
#             else:
#                 batch_size = 100
        
#         # Auto-detect optimal threshold for multiprocessing
#         if smart_threshold is None:
#             if self.cores >= 8:
#                 smart_threshold = 50
#             elif self.cores >= 4:
#                 smart_threshold = 100
#             else:
#                 smart_threshold = 200
        
#         self.batch_size = batch_size
#         self.smart_threshold = smart_threshold
        
#         # Initialize database writer and codec
#         self.db = InfluxWriterLP()
#         self.codec = TelemetryCodec(schema_path=self.schema_path)
        
#         # ===== מדדי ביצועים =====
#         self.total_packets_processed = 0
#         self.total_decode_time = 0.0
#         self.total_convert_time = 0.0
#         self.total_db_write_time = 0.0
#         self.total_processing_time = 0.0
#         self.batch_count = 0
        
#         # Log configuration
#         logger.info("=" * 70)
#         logger.info("TELEMETRY INGEST SERVER - CONFIGURATION")
#         logger.info("=" * 70)
#         logger.info(f"CPU Cores detected: {self.cores}")
#         logger.info(f"Batch size: {self.batch_size} packets")
#         logger.info(f"Smart decode threshold: {self.smart_threshold}")
#         logger.info(f"Multiprocessing: {'ENABLED' if self.cores >= 2 else 'DISABLED'}")
#         logger.info(f"Schema path: {self.schema_path}")
#         logger.info("=" * 70)

#     def _process_batch(self, payloads: List[bytes]) -> int:
#         """
#         Process a batch of telemetry packets with detailed timing measurements.
#         """
#         if not payloads:
#             return 0

#         batch_start = time.time()
#         self.batch_count += 1
        
#         logger.info("=" * 70)
#         logger.info(f"📦 BATCH #{self.batch_count} - Processing {len(payloads)} packets")
#         logger.info(f"   Threshold: {self.smart_threshold}")
#         logger.info(f"   Will use: {'MULTIPROCESSING' if len(payloads) >= self.smart_threshold else 'SINGLE-THREADED'}")
#         # ===== STEP 1: DECODE =====
#         decode_start = time.time()
        
#         if len(payloads) >= self.smart_threshold:
#             logger.info(f"🚀 Using MULTIPROCESSING (threshold: {self.smart_threshold})")
#         else:
#             logger.info(f"⚡ Using SINGLE-THREADED (threshold: {self.smart_threshold})")
        
#         results: List[DecodeResult] = TelemetryCodec.smart_decode(
#             payloads, 
#             threshold=self.smart_threshold
#         )
        
#         decode_time = time.time() - decode_start
#         self.total_decode_time += decode_time
        
#         logger.info(f"⏱️  DECODE: {decode_time*1000:.2f} ms | "
#                    f"Avg per packet: {(decode_time/len(payloads))*1000:.3f} ms")

#         # ===== STEP 2: CONVERT =====
#         convert_start = time.time()
        
#         records_by_table: Dict[str, List[Dict[str, Any]]] = {}
#         successful_count = 0
#         failed_count = 0

#         for result in results:
#             if not result.ok:
#                 logger.debug(f"Invalid packet: {result.error}")
#                 failed_count += 1
#                 continue

#             schema_id = result.data.get("_schema_id")
#             route = SCHEMA_ROUTES.get(schema_id)

#             if not route:
#                 logger.error(f"No route found for schema_id={schema_id}")
#                 failed_count += 1
#                 continue

#             data_to_convert = result.data.copy()
#             data_to_convert.pop("_schema_id", None)

#             try:
#                 record, table_name = convert(
#                     source_schema_path=route["source_schema_path"],
#                     target_schema_path=route["target_schema_path"],
#                     data=data_to_convert,
#                 )
#             except Exception as conv_err:
#                 logger.error(f"Conversion error for schema_id={schema_id}: {conv_err}")
#                 failed_count += 1
#                 continue

#             record["_schema_id"] = schema_id

#             if table_name not in records_by_table:
#                 records_by_table[table_name] = []
            
#             records_by_table[table_name].append(record)
#             successful_count += 1
        
#         convert_time = time.time() - convert_start
#         self.total_convert_time += convert_time
        
#         logger.info(f"⏱️  CONVERT: {convert_time*1000:.2f} ms | "
#                    f"Avg per packet: {(convert_time/successful_count if successful_count > 0 else 0)*1000:.3f} ms | "
#                    f"Success rate: {(successful_count/len(payloads)*100):.1f}%")

#         # ===== STEP 3: DATABASE WRITE =====
#         db_write_start = time.time()

#         for table_name, records in records_by_table.items():
#             try:
#                 logger.debug(f"Writing {len(records)} records to table '{table_name}'")
                
#                 # ===== במקום loop, עשי batch insert אחד! =====
#                 # הכיני את כל הנתונים
#                 all_records = []
#                 for record in records:
#                     schema_id = record.pop("_schema_id", None)
#                     # הוסיפי את schema_id בחזרה אם צריך
#                     record_copy = record.copy()
#                     record_copy["schema_id"] = schema_id
#                     all_records.append(record_copy)
                
#                 # כתיבה אחת ענקית במקום 500 קטנות!
#                 if hasattr(self.db, 'write_batch'):
#                     # אם יש פונקציית write_batch
#                     self.db.write_batch(table_name, all_records)
#                 else:
#                     # fallback - כתיבה רגילה
#                     for record in records:
#                         schema_id = record_copy.get("schema_id")
#                         record.pop("schema_id", None)
#                         self.db.write(table_name, record, schema_id=schema_id)
                
#             except Exception as db_err:
#                 logger.error(f"Failed to write batch to table '{table_name}': {db_err}")
#                 continue
#         # db_write_start = time.time()
        
#         # for table_name, records in records_by_table.items():
#         #     try:
#         #         logger.debug(f"Writing {len(records)} records to table '{table_name}'")
                
#         #         for record in records:
#         #             schema_id = record.pop("_schema_id", None)
#         #             self.db.write(table_name, record, schema_id=schema_id)
                
#         #     except Exception as db_err:
#         #         logger.error(f"Failed to write batch to table '{table_name}': {db_err}")
#         #         continue
        
#         db_write_time = time.time() - db_write_start
#         self.total_db_write_time += db_write_time
        
#         logger.info(f"⏱️  DB WRITE: {db_write_time*1000:.2f} ms | "
#                    f"Avg per packet: {(db_write_time/successful_count if successful_count > 0 else 0)*1000:.3f} ms")

#         # ===== BATCH SUMMARY =====
#         batch_total_time = time.time() - batch_start
#         self.total_processing_time += batch_total_time
#         self.total_packets_processed += len(payloads)
        
#         logger.info("─" * 70)
#         logger.info(f"📊 BATCH SUMMARY:")
#         logger.info(f"   Total time: {batch_total_time*1000:.2f} ms")
#         logger.info(f"   Avg per packet: {(batch_total_time/len(payloads))*1000:.2f} ms")
#         logger.info(f"   Throughput: {len(payloads)/batch_total_time:.0f} packets/sec")
#         logger.info(f"   Success: {successful_count}/{len(payloads)} ({(successful_count/len(payloads)*100):.1f}%)")
        
#         # Time breakdown
#         logger.info(f"   Time breakdown:")
#         logger.info(f"     - Decode:  {(decode_time/batch_total_time*100):5.1f}% ({decode_time*1000:.2f} ms)")
#         logger.info(f"     - Convert: {(convert_time/batch_total_time*100):5.1f}% ({convert_time*1000:.2f} ms)")
#         logger.info(f"     - DB Write:{(db_write_time/batch_total_time*100):5.1f}% ({db_write_time*1000:.2f} ms)")
#         logger.info("=" * 70)

#         return successful_count

#     async def IngestStream(self, request_iterator, context):
#         """
#         Handle streaming telemetry data ingestion.
#         """
#         received_count = 0
#         batch_buffer: List[bytes] = []
        
#         stream_start_time = time.time()
#         logger.info("🔌 New stream connection established")

#         try:
#             async for chunk in request_iterator:
#                 payload = chunk.payload
                
#                 if not payload:
#                     continue

#                 batch_buffer.append(payload)

#                 if len(batch_buffer) >= self.batch_size:
#                     count = self._process_batch(batch_buffer)
#                     received_count += count
#                     batch_buffer = []

#         except grpc.RpcError as e:
#             logger.warning(f"gRPC error during stream: {e.code()} - {e.details()}")
            
#         except Exception as e:
#             logger.error(f"Unexpected server error: {e}", exc_info=True)
#             await context.abort(grpc.StatusCode.INTERNAL, f"Server error: {e}")
#             return

#         # Process remaining packets
#         if batch_buffer:
#             logger.info(f"Processing final batch of {len(batch_buffer)} packets")
#             count = self._process_batch(batch_buffer)
#             received_count += count

#         # Flush database
#         try:
#             flush_start = time.time()
#             self.db.flush_remaining()
#             flush_time = time.time() - flush_start
#             logger.info(f"Database flush completed in {flush_time*1000:.2f} ms")
#         except Exception as flush_err:
#             logger.error(f"Error flushing database: {flush_err}")

#         # ===== STREAM SUMMARY =====
#         stream_total_time = time.time() - stream_start_time
        
#         logger.info("")
#         logger.info("=" * 70)
#         logger.info("🏁 STREAM COMPLETED - FINAL STATISTICS")
#         logger.info("=" * 70)
#         logger.info(f"Total packets processed: {received_count}")
#         logger.info(f"Total batches: {self.batch_count}")
#         logger.info(f"Total stream time: {stream_total_time:.2f} seconds")
#         logger.info(f"Overall throughput: {received_count/stream_total_time:.0f} packets/sec")
#         logger.info("")
#         logger.info(f"Average times per packet:")
#         logger.info(f"  - Decode:  {(self.total_decode_time/self.total_packets_processed if self.total_packets_processed > 0 else 0)*1000:.3f} ms")
#         logger.info(f"  - Convert: {(self.total_convert_time/self.total_packets_processed if self.total_packets_processed > 0 else 0)*1000:.3f} ms")
#         logger.info(f"  - DB Write:{(self.total_db_write_time/self.total_packets_processed if self.total_packets_processed > 0 else 0)*1000:.3f} ms")
#         logger.info(f"  - Total:   {(self.total_processing_time/self.total_packets_processed if self.total_packets_processed > 0 else 0)*1000:.3f} ms")
#         logger.info("")
#         logger.info(f"Total time breakdown:")
#         if self.total_processing_time > 0:
#             logger.info(f"  - Decode:  {(self.total_decode_time/self.total_processing_time*100):5.1f}% ({self.total_decode_time:.2f}s)")
#             logger.info(f"  - Convert: {(self.total_convert_time/self.total_processing_time*100):5.1f}% ({self.total_convert_time:.2f}s)")
#             logger.info(f"  - DB Write:{(self.total_db_write_time/self.total_processing_time*100):5.1f}% ({self.total_db_write_time:.2f}s)")
#         logger.info("=" * 70)
        
#         return pb2.IngestResponse(received_count=received_count)


# async def serve(schema_path: str = None, batch_size: int = None, smart_threshold: int = None):
#     """
#     Start the gRPC server.
#     """
#     server = grpc.aio.server()
#     pb2_grpc.add_TelemetryIngestServicer_to_server(
#         TelemetryIngestServicer(
#             schema_path=schema_path,
#             batch_size=batch_size,
#             smart_threshold=smart_threshold
#         ),
#         server
#     )

#     listen_addr = "[::]:50051"
#     server.add_insecure_port(listen_addr)

#     logger.info(f"🚀 gRPC server starting on {listen_addr}")

#     await server.start()
#     logger.info("✅ gRPC server is ready to accept connections")
    
#     await server.wait_for_termination()


# if __name__ == "__main__":
#     # Configuration
#     SCHEMA_PATH = os.path.join(
#         BASE_DIR, "src", "schemas", "schema", "telemetry.schema.json"
#     )
    
#     # Set to None for auto-detection
#     BATCH_SIZE = 500
#     SMART_THRESHOLD = 400
    
#     # Run the server
#     try:
#         asyncio.run(serve(
#             schema_path=SCHEMA_PATH,
#             batch_size=BATCH_SIZE,
#             smart_threshold=SMART_THRESHOLD
#         ))
#     except KeyboardInterrupt:
#         logger.info("Server stopped by user (Ctrl+C)")
#     except Exception as e:
#         logger.error(f"Server failed to start: {e}", exc_info=True)

#4.
import sys
import os
import asyncio
import grpc
import time
from typing import List, Dict, Any
from multiprocessing import cpu_count

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)

# from src.telemetry import convert, decode_packet
import protos.telemetry_ingest_pb2 as pb2
from TeleCruncher.src.telemetry.codec import TelemetryCodec
import protos.telemetry_ingest_pb2_grpc as pb2_grpc
from src.io.influx_writer import InfluxWriterLP
from src.utils.logging_config import setup_logging
from TeleCruncher.src.telemetry.codec import TelemetryCodec, DecodeResult
from src.telemetry.schema_loader import SCHEMA_ROUTES

logger = setup_logging()


class TelemetryIngestServicer(pb2_grpc.TelemetryIngestServicer):
    def __init__(self, schema_path: str = None, batch_size: int = None, smart_threshold: int = None):
        """
        Initialize the telemetry ingest servicer.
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
        
        # Initialize database writer and codec
        # self.db = InfluxWriterLP()
        import os
        # USE_MOCK_INFLUX = os.getenv("USE_MOCK_INFLUX", "true").lower() == "true"
        # if USE_MOCK_INFLUX:
        #     logger.warning("🔧 Using MOCK InfluxDB Writer (no real DB)")
        #     from src.io.mock_influx_writer import InfluxWriterLP
        # else:
        #     logger.info("🔌 Using REAL InfluxDB Writer")
        #     from src.io.influx_writer import InfluxWriterLP
        def _init_db(use_mock: bool = True):
            if use_mock:
                from src.io.mock_influx_writer import InfluxWriterLP
            else:
                from src.io.influx_writer import InfluxWriterLP
            return InfluxWriterLP()
        # self.db = InfluxWriterLP()
        self.db = _init_db(use_mock=os.getenv("USE_MOCK_INFLUX", "true").lower() == "true")
        self.codec = TelemetryCodec(schema_path=self.schema_path)
        
        # ===== מדדי ביצועים =====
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

    # def _process_batch(self, payloads: List[bytes]) -> int:
    #     """
    #     Process a batch of telemetry packets with detailed timing measurements.
    #     """
    #     if not payloads:
    #         return 0

    #     batch_start = time.time()
    #     self.batch_count += 1
        
    #     logger.info("=" * 70)
    #     logger.info(f"📦 BATCH #{self.batch_count} - Processing {len(payloads)} packets")
    #     logger.info(f"   Threshold: {self.smart_threshold}")
    #     logger.info(f"   Will use: {'MULTIPROCESSING' if len(payloads) >= self.smart_threshold else 'SINGLE-THREADED'}")
        
    #     # ===== STEP 1: DECODE =====
    #     decode_start = time.time()
        
    #     if len(payloads) >= self.smart_threshold:
    #         logger.info(f"🚀 Using MULTIPROCESSING (threshold: {self.smart_threshold})")
    #     else:
    #         logger.info(f"⚡ Using SINGLE-THREADED (threshold: {self.smart_threshold})")
        
    #     results: List[DecodeResult] = TelemetryCodec.smart_decode(
    #         payloads, 
    #         threshold=self.smart_threshold
    #     )
        
    #     decode_time = time.time() - decode_start
    #     self.total_decode_time += decode_time
        
    #     logger.info(f"⏱️  DECODE: {decode_time*1000:.2f} ms | "
    #                f"Avg per packet: {(decode_time/len(payloads))*1000:.3f} ms")

    #     # ===== STEP 2: CONVERT =====
    #     convert_start = time.time()
        
    #     # ✅ מבנה נכון: אוספים גם records וגם schema_ids
    #     records_by_table: Dict[str, List[Dict[str, Any]]] = {}
    #     schema_ids_by_table: Dict[str, List[int]] = {}  # ✅ הוספתי
        
    #     successful_count = 0
    #     failed_count = 0

    #     for result in results:
    #         if not result.ok:
    #             logger.debug(f"Invalid packet: {result.error}")
    #             failed_count += 1
    #             continue

    #         schema_id = result.data.get("_schema_id")
    #         route = SCHEMA_ROUTES.get(schema_id)

    #         if not route:
    #             logger.error(f"No route found for schema_id={schema_id}")
    #             failed_count += 1
    #             continue

    #         data_to_convert = result.data.copy()
    #         data_to_convert.pop("_schema_id", None)

    #         try:
    #             record, table_name = convert(
    #                 source_schema_path=route["source_schema_path"],
    #                 target_schema_path=route["target_schema_path"],
    #                 data=data_to_convert,
    #             )
    #         except Exception as conv_err:
    #             logger.error(f"Conversion error for schema_id={schema_id}: {conv_err}")
    #             failed_count += 1
    #             continue

    #         # ✅ אוספים לפי table (ללא _schema_id בתוך record)
    #         if table_name not in records_by_table:
    #             records_by_table[table_name] = []
    #             schema_ids_by_table[table_name] = []  # ✅ הוספתי
            
    #         records_by_table[table_name].append(record)
    #         schema_ids_by_table[table_name].append(schema_id)  # ✅ הוספתי
    #         successful_count += 1
        
    #     convert_time = time.time() - convert_start
    #     self.total_convert_time += convert_time
        
    #     logger.info(f"⏱️  CONVERT: {convert_time*1000:.2f} ms | "
    #                f"Avg per packet: {(convert_time/successful_count if successful_count > 0 else 0)*1000:.3f} ms | "
    #                f"Success rate: {(successful_count/len(payloads)*100):.1f}%")

    #     # ===== STEP 3: DATABASE WRITE (OPTIMIZED!) 🚀 =====
    #     db_write_start = time.time()
    #     total_written = 0

    #     # ✅ כתיבת batch אחת במקום loop!
    #     if hasattr(self.db, 'write_batch_multi_measurement'):
    #         # אם יש את הפונקציה החדשה - השתמשי בה
    #         write_results = self.db.write_batch_multi_measurement(
    #             records_by_measurement=records_by_table,
    #             schema_ids_by_measurement=schema_ids_by_table
    #         )
            
    #         for table_name, count in write_results.items():
    #             logger.debug(f"✅ Buffered {count} records to '{table_name}'")
    #             total_written += count
        
    #     else:
    #         # fallback - אם עדיין אין את הפונקציה החדשה
    #         logger.warning("write_batch_multi_measurement not found, using slower method")
            
    #         for table_name, records in records_by_table.items():
    #             schema_ids = schema_ids_by_table.get(table_name, [])
                
    #             if hasattr(self.db, 'write_batch'):
    #                 # יש write_batch לטבלה בודדת
    #                 count = self.db.write_batch(table_name, records, schema_ids=schema_ids)
    #                 total_written += count
    #             else:
    #                 # fallback אחרון - כתיבה אחד אחד (איטי!)
    #                 for i, record in enumerate(records):
    #                     schema_id = schema_ids[i] if i < len(schema_ids) else None
    #                     self.db.write(table_name, record, schema_id=schema_id)
    #                     total_written += 1
        
    #     db_write_time = time.time() - db_write_start
    #     self.total_db_write_time += db_write_time
        
    #     logger.info(f"⏱️  DB WRITE: {db_write_time*1000:.2f} ms | "
    #                f"Avg per packet: {(db_write_time/total_written if total_written > 0 else 0)*1000:.3f} ms | "
    #                f"Written: {total_written}/{successful_count}")

    #     # ===== BATCH SUMMARY =====
    #     batch_total_time = time.time() - batch_start
    #     self.total_processing_time += batch_total_time
    #     self.total_packets_processed += len(payloads)
        
    #     logger.info("─" * 70)
    #     logger.info(f"📊 BATCH SUMMARY:")
    #     logger.info(f"   Total time: {batch_total_time*1000:.2f} ms")
    #     logger.info(f"   Avg per packet: {(batch_total_time/len(payloads))*1000:.2f} ms")
    #     logger.info(f"   Throughput: {len(payloads)/batch_total_time:.0f} packets/sec")
    #     logger.info(f"   Success: {successful_count}/{len(payloads)} ({(successful_count/len(payloads)*100):.1f}%)")
        
    #     # Time breakdown
    #     logger.info(f"   Time breakdown:")
    #     logger.info(f"     - Decode:  {(decode_time/batch_total_time*100):5.1f}% ({decode_time*1000:.2f} ms)")
    #     logger.info(f"     - Convert: {(convert_time/batch_total_time*100):5.1f}% ({convert_time*1000:.2f} ms)")
    #     logger.info(f"     - DB Write:{(db_write_time/batch_total_time*100):5.1f}% ({db_write_time*1000:.2f} ms)")
    #     logger.info("=" * 70)

    #     return successful_count
    def _process_batch(self, payloads: List[bytes]) -> int:
        """Process a batch of telemetry packets with detailed timing measurements."""
        if not payloads:
            return 0

        logger.debug(f"[1] Starting batch with {len(payloads)} packets") 
        batch_start = time.time()
        self.batch_count += 1
        
        logger.info("=" * 70)
        logger.info(f"📦 BATCH #{self.batch_count} - Processing {len(payloads)} packets")
        
        # ===== STEP 1: DECODE =====
        logger.debug("[2] About to start DECODE") 
        # print(f"🔍 [2] About to start DECODE")  # ✅ DEBUG
        decode_start = time.time()
        
        # ✅ זה הקטע שכנראה תקוע!
        logger.debug("[3] Calling decode_packets_batch...") 
        # print(f"🔍 [3] Calling decode_packets_batch...")  # ✅ DEBUG
        results: List[DecodeResult] = self.codec.decode_packets_batch(payloads)
        # print(f"🔍 [4] Decode completed! Got {len(results)} results")  # ✅ DEBUG
        logger.debug(f"[4] Decode completed! Got {len(results)} results") 

        decode_time = time.time() - decode_start
        self.total_decode_time += decode_time
        
        logger.info(f"⏱️  DECODE: {decode_time*1000:.2f} ms")

        # ===== STEP 2: CONVERT =====
        logger.debug("[5] Starting CONVERT") 
        # print(f"🔍 [5] Starting CONVERT")  # ✅ DEBUG
        convert_start = time.time()
        
        records_by_table: Dict[str, List[Dict[str, Any]]] = {}
        schema_ids_by_table: Dict[str, List[int]] = {}
        
        successful_count = 0
        failed_count = 0

        for i, result in enumerate(results):
            if i % 100 == 0:  # כל 100 packets
                # print(f"🔍 [6] Processing result {i}/{len(results)}")  # ✅ DEBUG
                logger.debug(f" [6] Processing result {i}/{len(results)}") 

            if not result.ok:
                failed_count += 1
                continue

            schema_id = result.data.get("_schema_id")
            route = SCHEMA_ROUTES.get(schema_id)

            if not route:
                logger.error(f"No route found for schema_id={schema_id}")
                failed_count += 1
                continue

            # data_to_convert = result.data.copy()
            # data_to_convert.pop("_schema_id", None)
            data_to_convert = {k: v for k, v in result.data.items() if k != "_schema_id"}


            try:
                # ✅ כאן עשוי להיות הבעיה!
                # print(f"🔍 [7] Converting packet {i} with schema_id={schema_id}")  # ✅ DEBUG
                logger.debug(f"[7] Converting packet {i} with schema_id={schema_id}") 

                # record, table_name = convert(
                #     source_schema_path=route["source_schema_path"],
                #     target_schema_path=route["target_schema_path"],
                #     data=data_to_convert,
                # )
                record, table_name = TelemetryCodec.convert(
                    source_schema_path=route["source_schema_path"],
                    target_schema_path=route["target_schema_path"],
                    data=data_to_convert,
                )
                # print(f"🔍 [8] Conversion done for packet {i}")  # ✅ DEBUG
                
            except Exception as conv_err:
                logger.error(f"Conversion error: {conv_err}")
                failed_count += 1
                continue

            if table_name not in records_by_table:
                records_by_table[table_name] = []
                schema_ids_by_table[table_name] = []
            
            records_by_table[table_name].append(record)
            schema_ids_by_table[table_name].append(schema_id)
            successful_count += 1
        
        # print(f"🔍 [9] CONVERT completed")  # ✅ DEBUG
        convert_time = time.time() - convert_start
        self.total_convert_time += convert_time
        
        logger.info(f"⏱️  CONVERT: {convert_time*1000:.2f} ms | "
                   f"Avg per packet: {(convert_time/successful_count if successful_count > 0 else 0)*1000:.3f} ms | "
                   f"Success rate: {(successful_count/len(payloads)*100):.1f}%")

        # ===== STEP 3: DATABASE WRITE (OPTIMIZED!) 🚀 =====
        db_write_start = time.time()
        total_written = 0

        # ✅ כתיבת batch אחת במקום loop!
        if hasattr(self.db, 'write_batch_multi_measurement'):
            # אם יש את הפונקציה החדשה - השתמשי בה
            write_results = self.db.write_batch_multi_measurement(
                records_by_measurement=records_by_table,
                schema_ids_by_measurement=schema_ids_by_table
            )
            
            for table_name, count in write_results.items():
                logger.debug(f"✅ Buffered {count} records to '{table_name}'")
                total_written += count
        
        else:
            # fallback - אם עדיין אין את הפונקציה החדשה
            logger.warning("write_batch_multi_measurement not found, using slower method")
            
            for table_name, records in records_by_table.items():
                schema_ids = schema_ids_by_table.get(table_name, [])
                
                if hasattr(self.db, 'write_batch'):
                    # יש write_batch לטבלה בודדת
                    count = self.db.write_batch(table_name, records, schema_ids=schema_ids)
                    total_written += count
                else:
                    # fallback אחרון - כתיבה אחד אחד (איטי!)
                    for i, record in enumerate(records):
                        schema_id = schema_ids[i] if i < len(schema_ids) else None
                        self.db.write(table_name, record, schema_id=schema_id)
                        total_written += 1
        
        db_write_time = time.time() - db_write_start
        self.total_db_write_time += db_write_time
        
        logger.info(f"⏱️  DB WRITE: {db_write_time*1000:.2f} ms | "
                   f"Avg per packet: {(db_write_time/total_written if total_written > 0 else 0)*1000:.3f} ms | "
                   f"Written: {total_written}/{successful_count}")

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
    
    # Set to None for auto-detection
    BATCH_SIZE = 500
    SMART_THRESHOLD = 400
    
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