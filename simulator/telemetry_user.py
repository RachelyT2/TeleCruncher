from locust import User, task, between
import asyncio
from services.client.client_single import send_binary_file_sync
import time

SAMPLE_FILE = "../fake_data_generator/data/telemetry_20250909_113115_0000.bin"

class TelemetryUser(User):
    wait_time = between(0.01, 0.1)

    @task
    def send_telemetry(self):
        start_time = time.time()
        try:
            send_binary_file_sync(SAMPLE_FILE)
            response_time = int((time.time() - start_time) * 1000)

            self.environment.events.request_success.fire(
                request_type="gRPC",
                name="send_binary_file",
                response_time=response_time,
                response_length=0
            )
        except Exception as e:
            response_time = int((time.time() - start_time) * 1000)
            self.environment.events.request_failure.fire(
                request_type="gRPC",
                name="send_binary_file",
                response_time=response_time,
                exception=e
            )
