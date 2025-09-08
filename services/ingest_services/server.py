import sys
import os
import asyncio
import grpc
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from src.telemetry import decode_packet
import protos.telemetry_ingest_pb2 as pb2
import protos.telemetry_ingest_pb2_grpc as pb2_grpc
from src.io.influx_writer import InfluxWriter
from src.utils.logging_config import setup_logging

logger = setup_logging()
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

class TelemetryIngestServicer(pb2_grpc.TelemetryIngestServicer):
    def __init__(self, schema_path: str = None):
        self.schema_path =  os.path.join(BASE_DIR, "src", "schemas", "telemetry.schema.json")

        logger.info(f"Using schema path: {self.schema_path}")
        self.db = InfluxWriter()

    async def IngestStream(self, request_iterator, context):
        """
        Receives an asynchronous telemetry stream from the client (payload == one record).
        """
        received_count = 0

        try:
            async for chunk in request_iterator:
                payload = chunk.payload
                if not payload:
                    continue

                # decode using the new codec
                result = decode_packet(payload, schema_path=self.schema_path)

                if not result.ok:
                    logger.warning(f"Invalid packet: {result.error}")
                    continue

                record = result.data

                # write to InfluxDB
                try:
                    self.db.write("telemetry", record)
                    received_count += 1
                    logger.info(f"🚀 Received count: {received_count}")
                except Exception as db_err:
                    logger.error(f"Failed to write to DB: {db_err}")

        except grpc.RpcError as e:
            logger.warning(f"gRPC error: {e}")
            return
        except Exception as e:
            logger.error(f"❌ Server error: {e}")
            await context.abort(grpc.StatusCode.INTERNAL, f"Server error: {e}")
            return

        self.db.flush_remaining()

        return pb2.IngestResponse(received_count=received_count)



async def serve(schema_path: str = None):
    server = grpc.aio.server()
    pb2_grpc.add_TelemetryIngestServicer_to_server(TelemetryIngestServicer(schema_path), server)
    listen_addr = "[::]:50051"
    server.add_insecure_port(listen_addr)
    logger.info(f"🚀 gRPC server is running on {listen_addr}")
    await server.start()
    await server.wait_for_termination()


if __name__ == "__main__":
    SCHEMA_PATH = os.path.join(BASE_DIR, "src", "schemas", "telemetry.schema.json")
    asyncio.run(serve(SCHEMA_PATH))
