import os
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from src.utils.decorators import log_latency
from src.telemetry.schema import get_record_size_from_schema
from src.rabbitmq import RabbitMQ  
from .config import SAMPLES_DIR, SCHEMA_PATH


def send_binary_file(file_path: str, rabbitmq: RabbitMQ, queue_name: str = "telemetry_queue"):
    """
    read binary file according to schema and send each record as a message to RabbitMQ.
    """
    record_size = get_record_size_from_schema(SCHEMA_PATH)

    sent = 0
    with open(file_path, "rb") as f:
        while True:
            payload = f.read(record_size)
            if len(payload) != record_size:
                break
            sent += 1
            rabbitmq.publish(queue_name, payload)

    print(f":arrow_right: [{os.path.basename(file_path)}] Sent {sent} chunks to RabbitMQ")


@log_latency
def run_client_single_process():
    """
    Send all .bin files to RabbitMQ as a Producer.
    """
    files = [os.path.join(SAMPLES_DIR, f)
             for f in os.listdir(SAMPLES_DIR)
             if f.endswith(".bin")]

    if not files:
        print(":warning: No .bin files found in telemetry_samples directory")
        sys.exit(1)

    print(f":rocket: Starting upload of {len(files)} files to RabbitMQ")

    rabbitmq = RabbitMQ()

    for file_path in files:
        send_binary_file(file_path, rabbitmq)

    rabbitmq.close()
    print(":white_check_mark: All files sent successfully to RabbitMQ!")


if __name__ == "__main__":
    run_client_single_process()
