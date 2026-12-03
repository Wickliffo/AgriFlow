# Batch 5 — payment request and response schemas
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from app.models import PaymentState


class PaymentInstructionCreate(BaseModel):
    delivery_id: UUID
    idempotency_key: str = Field(min_length=8, max_length=160)
    recipient_phone: str = Field(min_length=3, max_length=32)
    currency: str = Field(default="KES", min_length=3, max_length=3)


class PaymentTransitionRequest(BaseModel):
    to_state: PaymentState
    reason: str = Field(min_length=3, max_length=255)
    actor: str = Field(default="system", min_length=1, max_length=80)
    provider_reference: str | None = Field(default=None, max_length=160)


class PaymentAttemptRead(BaseModel):
    id: UUID
    attempt_number: int
    state: PaymentState
    provider_reference: str | None
    error_code: str | None
    error_message: str | None


class PaymentInstructionRead(BaseModel):
    id: UUID
    delivery_id: UUID
    idempotency_key: str
    amount: Decimal
    currency: str
    recipient_phone: str
    state: PaymentState
    provider_reference: str | None
    attempts: list[PaymentAttemptRead] = []
