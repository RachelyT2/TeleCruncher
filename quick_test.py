#!/usr/bin/env python
import sys
import os

# הוסף את הנתיב
sys.path.insert(0, os.path.dirname(__file__))

print("🔍 Step 1: Import codec...")
try:
    from TeleCruncher.src.telemetry.codec import TelemetryCodec
    print("✅ TelemetryCodec imported")
except Exception as e:
    # print(f"❌ Failed: {e}")
    sys.exit(1)

print("\n🔍 Step 2: Import mock writer...")
try:
    from src.io.mock_influx_writer import InfluxWriterLP
    print("✅ InfluxWriterLP imported")
except Exception as e:
    # print(f"❌ Failed: {e}")
    sys.exit(1)

print("\n🔍 Step 3: Import server...")
try:
    # נסה את שני הדרכים
    try:
        from services.ingest_services import server
    except:
        from src.grpc import server
    print("✅ Server module imported")
except Exception as e:
    # print(f"❌ Failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n✅ All imports successful!")
print("Now try running the server...")