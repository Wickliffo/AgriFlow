# Batch 7 — callback validation schemas
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class CallbackRequest(BaseModel):
    event_id: str = Field(min_length=8, max_length=160)
    payment_id: UUID | None = None
    provider_reference: str | None = Field(default=None, max_length=160)
    result: str | None = Field(default=None, max_length=40)
    reason: str | None = Field(default=None, max_length=255)
    payload: dict[str, Any] = Field(default_factory=dict)


class CallbackIngestionResponse(BaseModel):
    event_id: str
    accepted: bool
    duplicate: bool
    matched: bool
    payment_state: str | None
    detail: str | None
