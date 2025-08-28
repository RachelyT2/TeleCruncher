import grpc
import os
import sys
import asyncio
import binascii
import base64

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import protos.telemetry_ingest_pb2 as pb2
import protos.telemetry_ingest_pb2_grpc as pb2_grpc

# אם את יודעת בבירור את הגודל מהסכמה — קבעי כאן:
RECORD_SIZE = 51

def try_decode_line(line: bytes) -> bytes:
    """
    מנסה להבין את תוכן השורה:
    1) אם זה טקסט hex תקין -> נחזיר bytes מ-decode hex
    2) אם זה base64 תקין -> נחזיר decoded bytes
    3) אחרת נחזיר את השורה כמו שהיא (בינארי גולמי)
    """
    s = None
    try:
        # ננסה לפרש כטקסט (ניקוי רווחים)
        s = line.decode("utf-8", errors="strict").strip()
    except Exception:
        # לא טקסט – נחזיר בינארי גולמי
        return line

    # ננסה HEX (רק תווים חוקיים וללא רווחים)
    hex_candidate = s.replace(" ", "")
    if len(hex_candidate) % 2 == 0:
        try:
            return binascii.unhexlify(hex_candidate)
        except Exception:
            pass

    # ננסה Base64 (ננקה רווחים ושבירות שורה)
    b64_candidate = "".join(s.split())
    # Base64 בדרך כלל באורך כפולה של 4, אבל ננסה בכל זאת:
    try:
        decoded = base64.b64decode(b64_candidate, validate=True)
        if decoded:
            return decoded
    except Exception:
        pass

    # לא hex ולא base64 — נחזיר את המקור (שורת טקסט כ-bytes)
    return line

async def send_binary_file(file_path: str):
    """
    שולח קובץ בינארי/טקסט — שורה אחת בכל פעם.
    כל שורה מומרת לבינארי גולמי, וחייבת להיות בדיוק RECORD_SIZE (=51) בתים.
    """
    if not os.path.exists(file_path):
        print(f"❌ Error: file not found: {file_path}")
        return

    async with grpc.aio.insecure_channel("localhost:50051") as channel:
        stub = pb2_grpc.TelemetryIngestStub(channel)

        async def request_iterator():
            sent = 0
            with open(file_path, "rb") as f:
                for i, line in enumerate(f, start=1):
                    line = line.rstrip(b"\r\n")
                    if not line:
                        continue

                    payload = try_decode_line(line)

                    if len(payload) != RECORD_SIZE:
                        print(f"⚠️ Skipping line #{i}: decoded length {len(payload)} != {RECORD_SIZE}")
                        continue

                    sent += 1
                    print(f"➡️ Sending record #{sent} ({len(payload)} bytes)")
                    yield pb2.TelemetryChunk(payload=payload)
                    await asyncio.sleep(0)


        try:
            response = await stub.IngestStream(request_iterator())
            print(f"🎯 Server responded: received_count={response.received_count}")
        except grpc.aio.AioRpcError as e:
            print(f"❌ gRPC Error: {e.code()} - {e.details()}")
        except Exception as e:
            print(f"❌ Other error: {e}")

if __name__ == "__main__":
    samples_dir = os.path.join(os.path.dirname(__file__), "telemetry_samples")
    file_path = os.path.join(samples_dir, "teleme_10_alt.bin")  # הקובץ שלך – שורה לכל רשומה
    asyncio.run(send_binary_file(file_path))
