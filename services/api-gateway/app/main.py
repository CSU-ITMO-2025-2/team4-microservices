import asyncio
import logging
from typing import Any, Dict, Optional

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.responses import JSONResponse

from .auth import create_access_token, decode_token
from .config import Settings, get_settings
from .schemas import (
    LoginRequest,
    TicketCreateRequest,
    TicketResponse,
    TicketUpdateRequest,
    TokenResponse,
)

logging.basicConfig(level=logging.INFO)
app = FastAPI(title="service-hub api-gateway")
auth_scheme = HTTPBearer(auto_error=False)


def get_http_client(request: Request) -> httpx.AsyncClient:
    client: Optional[httpx.AsyncClient] = getattr(request.app.state, "http_client", None)
    if client is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Upstream unavailable")
    return client


def get_app_settings(request: Request) -> Settings:
    return getattr(request.app.state, "settings", get_settings())


async def wait_for_ticket_service(app: FastAPI) -> None:
    settings: Settings = app.state.settings
    if settings.testing:
        return
    client: httpx.AsyncClient = app.state.http_client
    for attempt in range(15):
        try:
            response = await client.get("/healthz")
            if response.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        await asyncio.sleep(2)
    raise RuntimeError("ticket-service is not responding")


@app.on_event("startup")
async def startup_event() -> None:
    settings = get_settings()
    app.state.settings = settings
    app.state.http_client = httpx.AsyncClient(
        base_url=settings.ticket_service_url, timeout=settings.request_timeout
    )
    try:
        await wait_for_ticket_service(app)
    except RuntimeError as exc:
        if settings.testing:
            return
        raise exc


@app.on_event("shutdown")
async def shutdown_event() -> None:
    client: Optional[httpx.AsyncClient] = getattr(app.state, "http_client", None)
    if client:
        await client.aclose()


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(auth_scheme),
    settings: Settings = Depends(get_settings),
) -> str:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing credentials")
    payload = decode_token(credentials.credentials, settings)
    username = payload.get("sub")
    if not username:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload")
    return username


async def forward_request(
    method: str,
    path: str,
    *,
    request: Request,
    user: str,
    json_body: Optional[Dict[str, Any]] = None,
    query_params: Optional[Dict[str, Any]] = None,
) -> Response:
    client = get_http_client(request)
    headers = {"X-User-Id": user}
    try:
        resp = await client.request(
            method,
            path,
            headers=headers,
            json=json_body,
            params=query_params,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="ticket-service unavailable"
        ) from exc

    content_type = resp.headers.get("content-type", "")
    if "application/json" in content_type:
        body: Any = resp.json()
    else:
        body = resp.text

    if resp.status_code >= 400:
        raise HTTPException(status_code=resp.status_code, detail=body)
    return JSONResponse(status_code=resp.status_code, content=body)


@app.get("/healthz")
async def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz")
async def ready(request: Request) -> Dict[str, str]:
    settings: Settings = get_app_settings(request)
    if settings.testing:
        return {"status": "ready"}
    client = get_http_client(request)
    try:
        resp = await client.get("/healthz")
        if resp.status_code != 200:
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="ticket-service not ready")
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="ticket-service unavailable"
        ) from exc
    return {"status": "ready"}


@app.post("/auth/login", response_model=TokenResponse)
async def login(payload: LoginRequest, settings: Settings = Depends(get_settings)) -> TokenResponse:
    token = create_access_token(payload.username, settings)
    return TokenResponse(access_token=token)


@app.post("/tickets", response_model=TicketResponse)
async def create_ticket(
    ticket: TicketCreateRequest,
    request: Request,
    user: str = Depends(get_current_user),
) -> Response:
    return await forward_request(
        "post",
        "/tickets",
        request=request,
        user=user,
        json_body=ticket.model_dump(),
    )


@app.get("/tickets")
async def list_tickets(
    request: Request,
    user: str = Depends(get_current_user),
    status_filter: Optional[str] = None,
) -> Response:
    params = {"status": status_filter} if status_filter else None
    return await forward_request("get", "/tickets", request=request, user=user, query_params=params)


@app.patch("/tickets/{ticket_id}", response_model=TicketResponse)
async def update_ticket(
    ticket_id: str,
    updates: TicketUpdateRequest,
    request: Request,
    user: str = Depends(get_current_user),
) -> Response:
    return await forward_request(
        "patch",
        f"/tickets/{ticket_id}",
        request=request,
        user=user,
        json_body=updates.model_dump(),
    )
