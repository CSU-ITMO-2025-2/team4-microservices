import asyncio
import logging
from datetime import datetime, timezone
from typing import Dict, Optional
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from shared.events import TicketCreatedEvent

from .config import Settings, get_settings
from .database import Base, build_engine, build_session_factory, get_session, init_models
from .kafka_producer import KafkaProducer
from .models import Ticket
from .schemas import TicketCreate, TicketRead, TicketUpdate

logger = logging.getLogger(__name__)

logging.basicConfig(level=logging.INFO)
app = FastAPI(title="service-hub ticket-service")


def get_app_settings(request: Request) -> Settings:
    return getattr(request.app.state, "settings", get_settings())


def get_engine(request: Request) -> AsyncEngine:
    engine: Optional[AsyncEngine] = getattr(request.app.state, "engine", None)
    if engine is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not ready")
    return engine


def get_session_factory(request: Request) -> async_sessionmaker[AsyncSession]:
    factory: Optional[async_sessionmaker[AsyncSession]] = getattr(request.app.state, "session_factory", None)
    if factory is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not ready")
    return factory


def get_producer(request: Request) -> KafkaProducer:
    producer: Optional[KafkaProducer] = getattr(request.app.state, "producer", None)
    if producer is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Kafka not ready")
    return producer


async def wait_for_db(engine: AsyncEngine) -> None:
    attempts = 0
    while True:
        try:
            async with engine.connect() as conn:
                await conn.execute(select(1))
                return
        except Exception as exc:  # noqa: BLE001
            attempts += 1
            wait = min(2 * attempts, 10)
            logger.warning("Database connection failed (attempt %s): %s", attempts, exc)
            await asyncio.sleep(wait)


@app.on_event("startup")
async def startup_event() -> None:
    settings = get_settings()
    app.state.settings = settings
    app.state.engine = build_engine(settings)
    app.state.session_factory = build_session_factory(app.state.engine)
    app.state.producer = KafkaProducer(settings)

    if not settings.testing:
        await wait_for_db(app.state.engine)
    await init_models(app.state.engine)
    await app.state.producer.start()


@app.on_event("shutdown")
async def shutdown_event() -> None:
    producer: Optional[KafkaProducer] = getattr(app.state, "producer", None)
    if producer:
        await producer.stop()
    engine: Optional[AsyncEngine] = getattr(app.state, "engine", None)
    if engine:
        await engine.dispose()


async def session_dependency(
    request: Request,
) -> AsyncSession:
    factory = get_session_factory(request)
    async with factory() as session:
        yield session


@app.get("/healthz")
async def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz")
async def ready(request: Request) -> Dict[str, str]:
    settings = get_app_settings(request)
    engine = get_engine(request)
    producer = get_producer(request)
    if settings.testing:
        return {"status": "ready"}
    await wait_for_db(engine)
    if not producer.is_connected:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Kafka not ready")
    return {"status": "ready"}


@app.post("/tickets", response_model=TicketRead, status_code=status.HTTP_201_CREATED)
async def create_ticket(
    ticket: TicketCreate,
    request: Request,
    session: AsyncSession = Depends(session_dependency),
    x_user_id: Optional[str] = Header(default=None, convert_underscores=False, alias="X-User-Id"),
) -> TicketRead:
    if not x_user_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="X-User-Id header required")

    new_ticket = Ticket(
        title=ticket.title,
        description=ticket.description,
        priority=ticket.priority,
        status="open",
        created_by=x_user_id,
    )
    session.add(new_ticket)
    await session.commit()
    await session.refresh(new_ticket)

    producer = get_producer(request)
    event = TicketCreatedEvent(
        event_type="ticket_created",
        ticket_id=str(new_ticket.id),
        created_at=datetime.now(timezone.utc),
        title=new_ticket.title,
        priority=new_ticket.priority,
        created_by=new_ticket.created_by,
    )
    await producer.send_ticket_created(event)
    return TicketRead.model_validate(new_ticket)


@app.patch("/tickets/{ticket_id}", response_model=TicketRead)
async def update_ticket(
    ticket_id: UUID,
    updates: TicketUpdate,
    session: AsyncSession = Depends(session_dependency),
) -> TicketRead:
    result = await session.execute(select(Ticket).where(Ticket.id == ticket_id))
    ticket = result.scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    ticket.status = updates.status
    ticket.updated_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(ticket)
    return TicketRead.model_validate(ticket)


@app.get("/tickets")
async def list_tickets(
    status: Optional[str] = None,
    session: AsyncSession = Depends(session_dependency),
):
    stmt = select(Ticket)
    if status:
        stmt = stmt.where(Ticket.status == status)
    result = await session.execute(stmt)
    tickets = result.scalars().all()
    return [TicketRead.model_validate(t) for t in tickets]
