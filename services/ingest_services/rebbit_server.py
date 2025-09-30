import sys
import os
import uuid
import logging
import asyncio
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)

from src.telemetry import decode_packet, convert
from src.io.influx_writer import InfluxWriter
from src.rabbitmq.asinc_rebbitmq import AsyncRabbitMQ

# ------------------- Logging -------------------
def setup_logging():
    logger = logging.getLogger()
    if logger.handlers:
        return logger
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    )
    return logger

logger = setup_logging()

# ------------------- Telemetry Consumer -------------------
class TelemetryServer:
    def __init__(self, schema_path: str = None, queue_name="telemetry"):
        self.id = uuid.uuid4()
        self.schema_path = schema_path or os.path.join(BASE_DIR, "src", "schemas", "telemetry.schema.json")
        self.db = InfluxWriter()
        self.queue_name = queue_name
        self.received_count = 0

        # AsyncRabbitMQ
        self.rabbit = AsyncRabbitMQ()

    async def on_message(self, message):
        async with message.process():
            try:
                body = message.body
                logger.info(f"Received message: {body}")
                result = decode_packet(body, schema_path=self.schema_path)
                if not result.ok:
                    logger.warning(f"Invalid packet: {result.error}")
                    return

                record = result.data
                record = convert(
                    source_schema_path=None,
                    target_schema_path=None,
                    data=record
                )[0]
                self.db.write("telemetry", record)
                self.received_count += 1
                logger.info(f"Received count: {self.received_count}")

            except Exception as e:
                logger.error(f"Error processing message: {e}")

    async def run(self):
        logger.info(f"Telemetry Server {self.id} is starting")
        await self.rabbit.connect() 

        stop_event = asyncio.Event()

        async def shutdown():
            await stop_event.wait()

        try:
            logger.info(f"Starting AsyncRabbitMQ consumer on queue '{self.queue_name}'")
            await self.rabbit.consume(self.queue_name, self.on_message)
            await shutdown()
        except asyncio.CancelledError:
            logger.info("Shutting down consumer...")
        finally:
            await self.rabbit.close()
            self.db.flush_remaining()
            logger.info(f"Server {self.id} terminated. Total received: {self.received_count}")

# ------------------- Main -------------------
if __name__ == "__main__":
    SCHEMA_PATH = os.path.join(BASE_DIR, "src", "schemas", "telemetry.schema.json")
    server = TelemetryServer(schema_path=SCHEMA_PATH, queue_name="telemetry")
    asyncio.run(server.run())
