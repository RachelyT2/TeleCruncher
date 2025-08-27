import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import grpc
from concurrent import futures
import protos.telemetry_ingest_pb2 as pb2
import protos.telemetry_ingest_pb2_grpc as pb2_grpc

from ingest_service.codec_wrapper import CodecWrapper
from ingest_service.db_influx import InfluxWriter


class TelemetryIngestServicer(pb2_grpc.TelemetryIngestServicer):
    def __init__(self):
        # initialize codec + DB writer
        self.codec = CodecWrapper()
        self.db = InfluxWriter()
        self.count = 0

    async def IngestStream(self, request_iterator, context):
        """
        Handles a stream of telemetry chunks from a client.
        """
        async for chunk in request_iterator:
            # decode raw payload
            decoded = self.codec.decode(chunk.payload)

            # write to InfluxDB
            self.db.write("telemetry", decoded)

            # update counter
            self.count += 1

        return pb2.IngestResponse(received_count=self.count)


def serve():
    """
    Starts the gRPC server.
    """
    server = grpc.aio.server(futures.ThreadPoolExecutor(max_workers=10))
    pb2_grpc.add_TelemetryIngestServicer_to_server(TelemetryIngestServicer(), server)
    server.add_insecure_port("[::]:50051")
    print("🚀 gRPC server running on port 50051")
    return server


import asyncio

if __name__ == "__main__":
    loop = asyncio.get_event_loop()
    grpc_server = serve()
    loop.run_until_complete(grpc_server.start())
    try:
        loop.run_forever()
    except KeyboardInterrupt:
        print("Shutting down server...")
        loop.run_until_complete(grpc_server.stop(0))