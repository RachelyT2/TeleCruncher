import os
import asyncio
import aio_pika
import logging

logger = logging.getLogger(__name__)

class AsyncRabbitMQ:
    def __init__(self):
        self.user = os.getenv('RABBITMQ_USER', 'guest')
        self.password = os.getenv('RABBITMQ_PASSWORD', 'guest')
        self.host = os.getenv('RABBITMQ_HOST', '127.0.0.1')
        self.port = int(os.getenv('RABBITMQ_PORT', 5672))
        self.connection = None
        self.channel = None
        self._queues_cache = {}  # cache for already created queues

    async def connect(self):
        """create RabbitMQ connection"""
        try:
            connection_url = f"amqp://{self.user}:{self.password}@{self.host}:{self.port}/"
            logger.info(f"Connecting to RabbitMQ: {self.host}:{self.port}")
            
            self.connection = await aio_pika.connect_robust(connection_url)
            self.channel = await self.connection.channel()

            # Set QoS
            await self.channel.set_qos(prefetch_count=10)
            logger.info("Connected to RabbitMQ successfully")
            
        except Exception as e:
            logger.error(f"Failed to connect to RabbitMQ: {e}")
            raise

    async def close(self):
        """close the connection"""
        try:
            if self.connection and not self.connection.is_closed:
                await self.connection.close()
                logger.info("RabbitMQ connection closed")
        except Exception as e:
            logger.error(f"Error closing RabbitMQ connection: {e}")

    async def _ensure_queue(self, queue_name: str):
        """Ensure the queue exists (create it if not)"""
        if queue_name not in self._queues_cache:
            if not self.channel:
                raise Exception("Connection is not established. Call connect() first.")
            
            queue = await self.channel.declare_queue(
                queue_name, 
                durable=True,  # The queue will survive RabbitMQ restart
                auto_delete=False
            )
            self._queues_cache[queue_name] = queue
            logger.info(f"Queue '{queue_name}' declared/ensured")
        
        return self._queues_cache[queue_name]

    async def consume(self, queue_name: str, callback):
        """Consume messages from the queue"""
        if not self.channel:
            raise Exception("Connection is not established. Call connect() first.")
        
        queue = await self._ensure_queue(queue_name)
        await queue.consume(callback)
        logger.info(f"Started consuming from queue '{queue_name}'")

    async def publish(self, queue_name: str, message: bytes):
        """Publish a message to the queue"""
        if not self.channel:
            raise Exception("Connection is not established. Call connect() first.")
        
        try:
            # Ensure the queue exists
            await self._ensure_queue(queue_name)

            # Create a message with persistent delivery
            aio_message = aio_pika.Message(
                body=message,
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT  # The message will survive RabbitMQ restart
            )

            # Publish the message to the default exchange with the routing key as the queue name
            exchange = self.channel.default_exchange
            await exchange.publish(
                aio_message,
                routing_key=queue_name
            )
            
            logger.debug(f"Message sent to queue '{queue_name}': {len(message)} bytes")
            
        except Exception as e:
            logger.error(f"Failed to publish message to queue '{queue_name}': {e}")
            raise

    async def get_queue_info(self, queue_name: str):
        """Return information about the queue (for debugging)"""
        if not self.channel:
            raise Exception("Connection is not established. Call connect() first.")
        
        try:
            queue = await self._ensure_queue(queue_name)
            # Check the number of messages in the queue
            declare_result = await self.channel.declare_queue(queue_name, passive=True)
            return {
                'name': queue_name,
                'message_count': declare_result.method.message_count,
                'consumer_count': declare_result.method.consumer_count
            }
        except Exception as e:
            logger.error(f"Failed to get queue info for '{queue_name}': {e}")
            return None