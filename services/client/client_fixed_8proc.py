import grpc
import os
import sys
import asyncio

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..","..")))
from src.telemetry.schema import get_record_size_from_schema
from multiprocessing import Pool, cpu_count
from src.utils.decorators import log_latency
import protos.telemetry_ingest_pb2 as pb2
import protos.telemetry_ingest_pb2_grpc as pb2_grpc
from config import GRPC_SERVER, SAMPLES_DIR, SCHEMA_PATH

async def send_binary_file(file_path: str, server: str = GRPC_SERVER):
    """
    Sends a binary telemetry file to the gRPC server using streaming.
    """
    async with grpc.aio.insecure_channel(server) as channel:
        stub = pb2_grpc.TelemetryIngestStub(channel)

        async def request_iterator():
            sent = 0
            with open(file_path, "rb") as f:
                for line in f:
                    line = line.rstrip(b"\r\n")
                    if not line:
                        continue

                    sent += 1
                    yield pb2.TelemetryChunk(payload=line)
            print(f"➡️ [{os.path.basename(file_path)}] Sent {sent} chunks")

        record_size = get_record_size_from_schema(SCHEMA_PATH)
        async def request_iterator():
            sent = 0
            with open(file_path, "rb") as f:
                while True:
                    payload = f.read(record_size)
                    if len(payload) != record_size:
                        break
                    sent += 1
                    yield pb2.TelemetryChunk(payload=payload)
            print(f"➡️ [{os.path.basename(file_path)}] Sent {sent} chunks")


        try:
            response = await stub.IngestStream(request_iterator())
            print(f"🎯 [{os.path.basename(file_path)}] Server ack: received_count={response.received_count}")
        except grpc.aio.AioRpcError as e:
            print(f"❌ [{os.path.basename(file_path)}] gRPC Error: {e.code()} - {e.details()}")
        except Exception as e:
            print(f"❌ [{os.path.basename(file_path)}] Other error: {e}")


def run_file_process(file_path: str):
    asyncio.run(send_binary_file(file_path))


@log_latency
def run_client_8proc_pool(max_workers: int = 8):
    """
    Sends all .bin files using up to `max_workers` parallel processes.
    """
    files = [os.path.join(SAMPLES_DIR, f) for f in os.listdir(SAMPLES_DIR) if f.endswith(".bin")]

    if not files:
        print("⚠️ No .bin files found in telemetry_samples directory")
        sys.exit(1)

    workers = min(max_workers, cpu_count())

    print(f"🚀 Starting upload of {len(files)} files using up to {workers} parallel processes")

    with Pool(processes=workers) as pool:
        pool.map(run_file_process, files)

    print("✅ All files processed successfully!")


if __name__ == "__main__":
    run_client_8proc_pool()
