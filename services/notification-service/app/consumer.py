import asyncio
import contextlib
import logging
from typing import Optional

from aiokafka import AIOKafkaConsumer
from aiokafka.errors import KafkaError

from shared.events import TicketCreatedEvent

from .config import Settings

logger = logging.getLogger(__name__)


class TicketEventConsumer:
    def __init__(self, settings: Settings):
        self._settings = settings
        self._consumer: Optional[AIOKafkaConsumer] = None
        self._task: Optional[asyncio.Task] = None
        self._running = False

    async def start(self) -> None:
        if self._settings.testing:
            self._running = True
            return

        self._consumer = AIOKafkaConsumer(
            self._settings.kafka_topic,
            bootstrap_servers=self._settings.kafka_bootstrap_servers,
            group_id=self._settings.group_id,
            enable_auto_commit=True,
        )
        attempts = 0
        while True:
            try:
                await self._consumer.start()
                self._running = True
                self._task = asyncio.create_task(self._consume())
                logger.info("Kafka consumer started")
                return
            except KafkaError as exc:
                attempts += 1
                wait = min(2 * attempts, 15)
                logger.warning("Kafka consumer connection failed (attempt %s): %s", attempts, exc)
                await asyncio.sleep(wait)

    async def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        if self._consumer:
            await self._consumer.stop()

    async def _consume(self) -> None:
        assert self._consumer is not None
        async for msg in self._consumer:
            try:
                event = TicketCreatedEvent.from_json(msg.value.decode())
                if event.event_type == "ticket_created":
                    logger.info(
                        "NOTIFY: ticket_created ticket_id=%s title=%s created_by=%s",
                        event.ticket_id,
                        event.title,
                        event.created_by,
                    )
            except Exception as exc:  # noqa: BLE001
                logger.exception("Failed to handle message: %s", exc)
