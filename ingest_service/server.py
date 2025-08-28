# import sys
# import os
# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
# import grpc
# from concurrent import futures
# import protos.telemetry_ingest_pb2 as pb2
# import protos.telemetry_ingest_pb2_grpc as pb2_grpc

# from ingest_service.codec_wrapper import CodecWrapper
# from ingest_service.db_influx import InfluxWriter


# class TelemetryIngestServicer(pb2_grpc.TelemetryIngestServicer):
#     def __init__(self):
#         # initialize codec + DB writer
#         self.codec = CodecWrapper(
#             telemetry_file="telemetry.txt",
#             schema_file="schema.json")

#         # self.codec = CodecWrapper()
#         self.db = InfluxWriter()
#         self.count = 0

#     async def IngestStream(self, request_iterator, context):
#         """
#         Handles a stream of telemetry chunks from a client.
#         """
#         async for chunk in request_iterator:
#             # decode raw payload
#             decoded = self.codec.decode(chunk.payload)

#             # write to InfluxDB
#             self.db.write("telemetry", decoded)

#             # update counter
#             self.count += 1

#         return pb2.IngestResponse(received_count=self.count)


# def serve():
#     """
#     Starts the gRPC server.
#     """
#     server = grpc.aio.server(futures.ThreadPoolExecutor(max_workers=10))
#     pb2_grpc.add_TelemetryIngestServicer_to_server(TelemetryIngestServicer(), server)
#     server.add_insecure_port("[::]:50051")
#     print("🚀 gRPC server running on port 50051")
#     return server


# import asyncio

# if __name__ == "__main__":
#     loop = asyncio.get_event_loop()
#     grpc_server = serve()
#     loop.run_until_complete(grpc_server.start())
#     try:
#         loop.run_forever()
#     except KeyboardInterrupt:
#         print("Shutting down server...")
#         loop.run_until_complete(grpc_server.stop(0))

# import sys
# import os
# import asyncio
# import grpc
# import logging

# # ודא שה־path לפרוייקט נכון
# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# import protos.telemetry_ingest_pb2 as pb2
# import protos.telemetry_ingest_pb2_grpc as pb2_grpc

# from ingest_service.codec_wrapper import CodecWrapper
# from ingest_service.db_influx import InfluxWriter

# # הגדרת לוגים
# logging.basicConfig(level=logging.INFO)
# logger = logging.getLogger(__name__)


# class TelemetryIngestServicer(pb2_grpc.TelemetryIngestServicer):
#     def __init__(self, schema_path: str = None):
#         self.codec = CodecWrapper(schema_file=schema_path)
#         self.db = InfluxWriter()
#         self.count = 0

#     async def IngestStream(self, request_iterator, context):
#         """
#         מטפל בזרם חבילות מהלקוח.
#         כל chunk.payload יכול להכיל 0..N רשומות רצופות.
#         השיטה מפענחת את כולן ומכניסה ל־DB.
#         """
#         async for chunk in request_iterator:
#             try:
#                 payload = chunk.payload
#                 if not payload:
#                     continue

#                 # decode returns list of dicts
#                 records = self.codec.decode(payload)
#                 if not records:
#                     continue  # partial tail

#                 # כתיבה ל־DB: כל dict בנפרד
#                 for rec in records:
#                     self.db.write("telemetry", rec)
#                 self.count += len(records)

#             except grpc.RpcError:
#                 await context.abort(grpc.StatusCode.INTERNAL, "gRPC error while processing chunk")
#             except Exception as e:
#                 logger.error(f"❌ Error while processing chunk: {e}")
#                 await context.abort(grpc.StatusCode.INTERNAL, f"Server error: {e}")

#         # flush tail אם נשאר משהו
#         remaining = self.codec.flush()
#         if remaining:
#             self.db.write("telemetry", remaining)
#             self.count += 1

#         return pb2.IngestResponse(received_count=self.count)


# async def serve(host: str = "[::]", port: int = 50051, schema_path: str = None):
#     server = grpc.aio.server()
#     pb2_grpc.add_TelemetryIngestServicer_to_server(
#         TelemetryIngestServicer(schema_path=schema_path), server
#     )
#     bind_addr = f"{host}:{port}"
#     server.add_insecure_port(bind_addr)
#     logger.info(f"🚀 gRPC server running on {bind_addr}")
#     await server.start()
#     await server.wait_for_termination()


# if __name__ == "__main__":
#     schema_path = os.path.join(os.path.dirname(__file__), "schema.json")
#     try:
#         asyncio.run(serve(schema_path=schema_path))
#     except KeyboardInterrupt:
#         logger.info("🛑 Server stopped")


import sys
import os
import asyncio
import grpc
import logging

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import protos.telemetry_ingest_pb2 as pb2
import protos.telemetry_ingest_pb2_grpc as pb2_grpc

from ingest_service.codec_wrapper import CodecWrapper
from ingest_service.db_influx import InfluxWriter

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TelemetryIngestServicer(pb2_grpc.TelemetryIngestServicer):
    def __init__(self, schema_path: str = None):
        self.codec = CodecWrapper(schema_file=schema_path)
        self.db = InfluxWriter()

    async def IngestStream(self, request_iterator, context):
        """
        מקבל מהלקוח טלמטריה בודדת (payload == רשומה אחת).
        """
        received_count = 0
        try:
            async for chunk in request_iterator:
                payload = chunk.payload
                if not payload:
                    continue

                record = self.codec.decode_one(payload)
                self.db.write("telemetry", record)
                received_count += 1
                logger.info(f"🚀 count now: {received_count}")


        except grpc.RpcError:
            # כבר נשלח abort למעלה; לא ננסה שוב
            return
        except Exception as e:
            logger.error(f"❌ Server error: {e}")
            await context.abort(grpc.StatusCode.INTERNAL, f"Server error: {e}")
            return

        return pb2.IngestResponse(received_count=received_count)


async def serve(host: str = "[::]", port: int = 50051, schema_path: str = None):
    server = grpc.aio.server()
    pb2_grpc.add_TelemetryIngestServicer_to_server(
        TelemetryIngestServicer(schema_path=schema_path), server
    )
    bind_addr = f"{host}:{port}"
    server.add_insecure_port(bind_addr)
    logger.info(f"🚀 gRPC server running on {bind_addr}")
    await server.start()
    await server.wait_for_termination()


if __name__ == "__main__":
    schema_path = os.path.join(os.path.dirname(__file__), "schema.json")
    try:
        asyncio.run(serve(schema_path=schema_path))
    except KeyboardInterrupt:
        logger.info("🛑 Server stopped")
