import grpc
import os
import sys
import asyncio
import binascii
import base64
from multiprocessing import Process
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import protos.telemetry_ingest_pb2 as pb2
import protos.telemetry_ingest_pb2_grpc as pb2_grpc
from config import GRPC_SERVER, RECORD_SIZE, SAMPLES_DIR

def try_decode_line(line: bytes) -> bytes:
    """
    Try to parse a line:- Try HEX → Base64 → raw
    """
    try:
        s = line.decode("utf-8", errors="strict").strip()
    except Exception:
        return line

    # Try HEX decoding
    hex_candidate = s.replace(" ", "")
    if len(hex_candidate) % 2 == 0:
        try:
            return binascii.unhexlify(hex_candidate)
        except Exception:
            pass

    # Try Base64 decoding
    b64_candidate = "".join(s.split())
    try:
        decoded = base64.b64decode(b64_candidate, validate=True)
        if decoded:
            return decoded
    except Exception:
        pass
    return line


async def send_binary_file(file_path: str, server: str = GRPC_SERVER):
    """
    Sends a binary telemetry file to the gRPC server using streaming.
    Each line in the file = one telemetry record.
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

                    payload = try_decode_line(line)

                    # Skip invalid record sizes
                    if len(payload) != RECORD_SIZE:
                        print(f"⚠️ [{os.path.basename(file_path)}] Skipping invalid line "
                            f"(got {len(payload)} bytes, expected {RECORD_SIZE})")
                        continue

                    sent += 1
                    print(f"➡️ [{os.path.basename(file_path)}] Sending #{sent} ({len(payload)} bytes)")
                    yield pb2.TelemetryChunk(payload=payload)
        try:
            response = await stub.IngestStream(request_iterator())
            print(
                f"🎯 [{os.path.basename(file_path)}] Server ack: "
                f"received_count={response.received_count}")
        except grpc.aio.AioRpcError as e:
            print(f"❌ [{os.path.basename(file_path)}] gRPC Error: {e.code()} - {e.details()}")
        except Exception as e:
            print(f"❌ [{os.path.basename(file_path)}] Other error: {e}")


def run_file_process(file_path: str):
    """
    Runs the async telemetry sender in a separate process.
    """
    asyncio.run(send_binary_file(file_path))

if __name__ == "__main__":
    # Collect all .bin files from telemetry_samples
    files = [os.path.join(SAMPLES_DIR, f)
        for f in os.listdir(SAMPLES_DIR)
        if f.endswith(".bin")]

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

    print("✅ All processes finished")
