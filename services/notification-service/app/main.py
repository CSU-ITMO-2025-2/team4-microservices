import logging
from typing import Dict, Optional

from fastapi import FastAPI, HTTPException, Request, status

from .config import Settings, get_settings
from .consumer import TicketEventConsumer

logger = logging.getLogger(__name__)

logging.basicConfig(level=logging.INFO)
app = FastAPI(title="service-hub notification-service")


def get_app_settings(request: Request) -> Settings:
    return getattr(request.app.state, "settings", get_settings())


def get_consumer(request: Request) -> TicketEventConsumer:
    consumer: Optional[TicketEventConsumer] = getattr(request.app.state, "consumer", None)
    if consumer is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Consumer not ready")
    return consumer


@app.on_event("startup")
async def startup_event() -> None:
    settings = get_settings()
    app.state.settings = settings
    app.state.consumer = TicketEventConsumer(settings)
    await app.state.consumer.start()


@app.on_event("shutdown")
async def shutdown_event() -> None:
    consumer: Optional[TicketEventConsumer] = getattr(app.state, "consumer", None)
    if consumer:
        await consumer.stop()


@app.get("/healthz")
async def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz")
async def ready(request: Request) -> Dict[str, str]:
    settings = get_app_settings(request)
    consumer = get_consumer(request)
    if settings.testing:
        return {"status": "ready"}
    if not consumer._running:  # type: ignore[attr-defined]
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Kafka not connected")
    return {"status": "ready"}
