import os

# gRPC server configuration
GRPC_SERVER = "localhost:50051"

# Telemetry
RECORD_SIZE = 48

# Directory for samples
SAMPLES_DIR = os.path.join(os.path.dirname(__file__), "telemetry_samples")
