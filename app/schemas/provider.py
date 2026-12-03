# Batch 6 — simulated provider schemas
from pydantic import BaseModel

from app.schemas.payments import PaymentInstructionRead


class PaymentSubmissionRequest(BaseModel):
    scenario: str = "success"


class PaymentSubmissionResponse(BaseModel):
    payment: PaymentInstructionRead
    provider: str
    accepted: bool
    outcome: str
    provider_reference: str | None
    callback_payload: dict[str, object] | None
