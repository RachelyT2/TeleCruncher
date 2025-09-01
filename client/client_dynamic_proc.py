import grpc
import os
import sys
import asyncio
import binascii
import base64
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from multiprocessing import Process
from utils.decorators import log_latency
import protos.telemetry_ingest_pb2 as pb2
import protos.telemetry_ingest_pb2_grpc as pb2_grpc
from config import GRPC_SERVER, RECORD_SIZE, SAMPLES_DIR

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

                    payload = line

                    if len(payload) != RECORD_SIZE:
                        print(f"⚠️ [{os.path.basename(file_path)}] Skipping invalid line "
                              f"(got {len(payload)} bytes, expected {RECORD_SIZE})")
                        continue

                    sent += 1
                    print(f"➡️ [{os.path.basename(file_path)}] Sending #{sent} ({len(payload)} bytes)")
                    yield pb2.TelemetryChunk(payload=payload)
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
def run_client_dynamic_proc():
    """
    Send all files using multiprocessing (dynamic, like original code).
    """
    files = [os.path.join(SAMPLES_DIR, f) for f in os.listdir(SAMPLES_DIR) if f.endswith(".bin")]

    if not files:
        print("⚠️ No .bin files found in telemetry_samples directory")
        sys.exit(1)

    print(f"🚀 Sending {len(files)} files in parallel with multiprocessing")

    procs = []
    for f in files:
        p = Process(target=run_file_process, args=(f,))
        p.start()
        procs.append(p)

    for p in procs:
        p.join()

if __name__ == "__main__":
    run_client_dynamic_proc()
