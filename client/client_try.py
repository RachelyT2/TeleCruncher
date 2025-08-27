import grpc
import json
import os
import sys
import asyncio

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import protos.telemetry_ingest_pb2 as pb2
import protos.telemetry_ingest_pb2_grpc as pb2_grpc


def load_text_file(file_path: str):
    """
    Loads a text file where each line is JSON.
    """
    with open(file_path, "r") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


async def send_telemetry(file_path: str):
    """
    Sends a telemetry stream to the server.
    """
    async with grpc.aio.insecure_channel("localhost:50051") as channel:
        stub = pb2_grpc.TelemetryIngestStub(channel)

        async def request_iterator():
            for record in load_text_file(file_path):
                payload = json.dumps(record).encode("utf-8")
                print(f"➡️ Sending: {payload}")
                yield pb2.TelemetryChunk(payload=payload)
                await asyncio.sleep(0)  # tiny pause to let server process

        try:
            response = await stub.IngestStream(request_iterator())
            print(f"🎯 Server responded: received_count={response.received_count}")
        except asyncio.CancelledError:
            print("⚠️ The request was cancelled by the server or client.")
        except grpc.aio.AioRpcError as e:
            print(f"❌ gRPC Error: {e.code()} - {e.details()}")
        except Exception as e:
            print(f"❌ Other error: {e}")


if __name__ == "__main__":
    samples_dir = os.path.join(os.path.dirname(__file__), "telemetry_samples")
    file_path = os.path.join(samples_dir, "telemetry.txt")
    asyncio.run(send_telemetry(file_path))
