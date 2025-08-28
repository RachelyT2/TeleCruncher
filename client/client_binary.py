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


def try_decode_line(line: bytes) -> bytes:
    """נסה לפרש שורה: HEX → Base64 → גולמי"""
    try:
        s = line.decode("utf-8", errors="strict").strip()
    except Exception:
        return line

    # Hex
    hex_candidate = s.replace(" ", "")
    if len(hex_candidate) % 2 == 0:
        try:
            return binascii.unhexlify(hex_candidate)
        except Exception:
            pass

    # Base64
    b64_candidate = "".join(s.split())
    try:
        decoded = base64.b64decode(b64_candidate, validate=True)
        if decoded:
            return decoded
    except Exception:
        pass

    return line


async def send_binary_file(file_path: str, server: str = "localhost:50051"):
    """שולח קובץ בינארי/טקסט שורה־שורה לשרת gRPC"""
    if not os.path.exists(file_path):
        print(f"❌ Error: file not found: {file_path}")
        return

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
                    sent += 1
                    print(f"➡️ [{os.path.basename(file_path)}] Sending record #{sent} ({len(payload)} bytes)")
                    yield pb2.TelemetryChunk(payload=payload)
                    await asyncio.sleep(0)

        try:
            response = await stub.IngestStream(request_iterator())
            print(f"🎯 [{os.path.basename(file_path)}] Server responded: received_count={response.received_count}")
        except grpc.aio.AioRpcError as e:
            print(f"❌ [{os.path.basename(file_path)}] gRPC Error: {e.code()} - {e.details()}")
        except Exception as e:
            print(f"❌ [{os.path.basename(file_path)}] Other error: {e}")


def run_file_process(file_path: str):
    """עטיפה להריץ בכל תהליך"""
    asyncio.run(send_binary_file(file_path))


if __name__ == "__main__":
    samples_dir = os.path.join(os.path.dirname(__file__), "telemetry_samples")
    files = [os.path.join(samples_dir, f) for f in os.listdir(samples_dir) if f.endswith(".bin")]

    if not files:
        print("⚠️ No .bin files found in telemetry_samples directory")
        sys.exit(1)

    print(f"🚀 Starting to send {len(files)} files in parallel with multiprocessing")

    procs = []
    for f in files:
        p = Process(target=run_file_process, args=(f,))
        p.start()
        procs.append(p)

    for p in procs:
        p.join()

    print("✅ All processes finished")
