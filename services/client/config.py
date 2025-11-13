import os

# gRPC server configuration
GRPC_SERVER = "localhost:50051"

# Directory for samples
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
SAMPLES_DIR = os.path.join(BASE_DIR, "fake_data_generator/data")

SCHEMA_PATH = os.path.join(BASE_DIR, "src", "schemas","schema", "telemetry.schema.json")


