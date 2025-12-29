from typing import Optional

from pydantic import BaseModel


class LoginRequest(BaseModel):
    username: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TicketCreateRequest(BaseModel):
    title: str
    description: Optional[str] = None
    priority: str


class TicketUpdateRequest(BaseModel):
    status: str


class TicketResponse(BaseModel):
    id: str
    title: str
    description: Optional[str] = None
    status: str
    priority: str
    created_by: str
    created_at: str
    updated_at: str
