import asyncio
import logging
from typing import Optional

from aiokafka import AIOKafkaProducer
from aiokafka.errors import KafkaError

from shared.events import TicketCreatedEvent

from .config import Settings

logger = logging.getLogger(__name__)


class KafkaProducer:
    def __init__(self, settings: Settings):
        self._settings = settings
        self._producer: Optional[AIOKafkaProducer] = None
        self._topic = settings.kafka_topic

    async def start(self) -> None:
        if self._settings.testing:
            return
        self._producer = AIOKafkaProducer(
            bootstrap_servers=self._settings.kafka_bootstrap_servers,
            enable_idempotence=True,
        )
        attempts = 0
        while True:
            try:
                await self._producer.start()
                logger.info("Kafka producer connected")
                return
            except KafkaError as exc:
                attempts += 1
                wait = min(2 * attempts, 15)
                logger.warning("Kafka connection failed (attempt %s): %s", attempts, exc)
                await asyncio.sleep(wait)

    async def stop(self) -> None:
        if self._producer:
            await self._producer.stop()

    @property
    def is_connected(self) -> bool:
        if self._settings.testing:
            return True
        return self._producer is not None

    async def send_ticket_created(self, event: TicketCreatedEvent) -> None:
        if self._settings.testing:
            return
        if not self._producer:
            raise RuntimeError("Producer not started")
        payload = event.to_json().encode()
        key = event.ticket_id.encode()
        await self._producer.send_and_wait(self._topic, value=payload, key=key)
