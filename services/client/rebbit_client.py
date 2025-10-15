import grpc
import os
import sys
import asyncio
import aiofiles
import logging

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from src.utils.decorators import log_latency
from src.telemetry.schema import get_record_size_from_schema
from src.rabbitmq.asinc_rebbitmq import AsyncRabbitMQ
from config import GRPC_SERVER, SAMPLES_DIR, SCHEMA_PATH

logger = logging.getLogger(__name__)

async def send_binary_file(file_path: str, rabbitmq: AsyncRabbitMQ, queue_name: str = "telemetry"):
    """
    read binary file and send each record as a message to RabbitMQ.
    """
    try:
        record_size = get_record_size_from_schema(SCHEMA_PATH)
        logger.info(f"Record size from schema: {record_size} bytes")
        
        if not os.path.exists(file_path):
            logger.error(f"File not found: {file_path}")
            return 0
            
        file_size = os.path.getsize(file_path)
        expected_records = file_size // record_size
        logger.info(f"File size: {file_size} bytes, expected records: {expected_records}")

        sent = 0
        async with aiofiles.open(file_path, "rb") as f:
            while True:
                payload = await f.read(record_size)
                if len(payload) != record_size:
                    if len(payload) > 0:
                        logger.warning(f"Incomplete record at end: {len(payload)} bytes (expected {record_size})")
                    break
                
                try:
                    await rabbitmq.publish(queue_name, payload)
                    sent += 1

                    if sent % 1000 == 0:  # Log every 1000 records
                        logger.info(f"Sent {sent} records so far...")
                        
                except Exception as e:
                    logger.error(f"Failed to send record {sent + 1}: {e}")
                    # In case of error, continue to try the next record
                    continue

        logger.info(f"[{os.path.basename(file_path)}] Successfully sent {sent}/{expected_records} records to RabbitMQ")
        return sent
        
    except Exception as e:
        logger.error(f"Error processing file {file_path}: {e}")
        return 0


@log_latency
async def run_client_single_process(rabbitmq: AsyncRabbitMQ, queue_name: str = "telemetry"):
    """
    Send all .bin files sequentially in a single process.
    """
    try:
        files = [os.path.join(SAMPLES_DIR, f)
                 for f in os.listdir(SAMPLES_DIR)
                 if f.endswith(".bin")]

        if not files:
            logger.warning(f"No .bin files found in {SAMPLES_DIR}")
            return

        logger.info(f"Starting upload of {len(files)} files sequentially to queue '{queue_name}'")

        total_sent = 0
        for file_path in files:
            sent = await send_binary_file(file_path, rabbitmq, queue_name)
            total_sent += sent

        # Check queue info after sending all files
        queue_info = await rabbitmq.get_queue_info(queue_name)
        if queue_info:
            logger.info(f"Queue '{queue_name}' status: {queue_info['message_count']} messages, {queue_info['consumer_count']} consumers")

        logger.info(f"All files processed! Total records sent: {total_sent}")
        
    except Exception as e:
        logger.error(f"Error in run_client_single_process: {e}")
        raise


async def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    )
    
    rabbitmq = AsyncRabbitMQ()
    
    try:
        logger.info("Connecting to RabbitMQ...")
        await rabbitmq.connect()
        
        await run_client_single_process(rabbitmq)
        
    except Exception as e:
        logger.error(f"Application error: {e}")
        raise
    finally:
        logger.info("Closing RabbitMQ connection...")
        await rabbitmq.close()


if __name__ == "__main__":
    asyncio.run(main())