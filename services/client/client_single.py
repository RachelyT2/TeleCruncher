import grpc
import os
import sys
import asyncio

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from src.utils.decorators import log_latency
from src.telemetry.schema import get_record_size_from_schema
from src.telemetry.schema import get_record_size_from_schema
import protos.telemetry_ingest_pb2 as pb2
import protos.telemetry_ingest_pb2_grpc as pb2_grpc
from .config import GRPC_SERVER, SAMPLES_DIR, SCHEMA_PATH


async def send_binary_file(file_path: str, server: str = GRPC_SERVER):
    """
    Sends a binary telemetry file to the gRPC server using streaming.
    Each chunk = one telemetry record.
    Each chunk = one telemetry record.
    """
    async with grpc.aio.insecure_channel(server) as channel:
        stub = pb2_grpc.TelemetryIngestStub(channel)

        record_size = get_record_size_from_schema(SCHEMA_PATH)

        record_size = get_record_size_from_schema(SCHEMA_PATH)

        async def request_iterator():
            sent = 0
            with open(file_path, "rb") as f:
                while True:
                    payload = f.read(record_size)
                    if len(payload) != record_size:
                        break
                while True:
                    payload = f.read(record_size)
                    if len(payload) != record_size:
                        break
                    sent += 1
                    yield pb2.TelemetryChunk(payload=payload)
            print(f":arrow_right: [{os.path.basename(file_path)}] Sent {sent} chunks")

            print(f":arrow_right: [{os.path.basename(file_path)}] Sent {sent} chunks")

        try:
            response = await stub.IngestStream(request_iterator())
            print(f":dart: [{os.path.basename(file_path)}] Server ack: received_count={response.received_count}")
            print(f":dart: [{os.path.basename(file_path)}] Server ack: received_count={response.received_count}")
        except grpc.aio.AioRpcError as e:
            print(f":x: [{os.path.basename(file_path)}] gRPC Error: {e.code()} - {e.details()}")
            print(f":x: [{os.path.basename(file_path)}] gRPC Error: {e.code()} - {e.details()}")
        except Exception as e:
            print(f":x: [{os.path.basename(file_path)}] Other error: {e}")

            print(f":x: [{os.path.basename(file_path)}] Other error: {e}")


@log_latency
def run_client_single_process():
    """
    Sends all .bin files sequentially in a single process.
    Sends all .bin files sequentially in a single process.
    """
    files = [os.path.join(SAMPLES_DIR, f)
             for f in os.listdir(SAMPLES_DIR)
             if f.endswith(".bin")]
    files = [os.path.join(SAMPLES_DIR, f)
             for f in os.listdir(SAMPLES_DIR)
             if f.endswith(".bin")]

    if not files:
        print(":warning: No .bin files found in telemetry_samples directory")
        print(":warning: No .bin files found in telemetry_samples directory")
        sys.exit(1)

    print(f":rocket: Starting upload of {len(files)} files sequentially")

    print(f":rocket: Starting upload of {len(files)} files sequentially")

    for file_path in files:
        asyncio.run(send_binary_file(file_path))

    print(":white_check_mark: All files processed successfully!")


    print(":white_check_mark: All files processed successfully!")


if __name__ == "__main__":
    run_client_single_process()
    run_client_single_process()