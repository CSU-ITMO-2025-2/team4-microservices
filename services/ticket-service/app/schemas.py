from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class TicketCreate(BaseModel):
    title: str = Field(..., min_length=1)
    description: Optional[str] = None
    priority: str = Field(..., min_length=1)


class TicketUpdate(BaseModel):
    status: str = Field(..., min_length=1)

    @field_validator("status")
    @classmethod
    def validate_status(cls, value: str) -> str:
        allowed = {"open", "in_progress", "closed"}
        if value not in allowed:
            raise ValueError(f"status must be one of {allowed}")
        return value


class TicketRead(BaseModel):
    id: UUID
    title: str
    description: Optional[str] = None
    status: str
    priority: str
    created_by: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
