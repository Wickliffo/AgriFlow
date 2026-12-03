# Batch 6 — provider simulation routes
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.provider import PaymentSubmissionRequest, PaymentSubmissionResponse
from app.services import provider

router = APIRouter(prefix="/v1/payments", tags=["payment-provider"])


@router.post("/{payment_id}/submit", response_model=PaymentSubmissionResponse)
def submit_payment(
    payment_id: UUID,
    payload: PaymentSubmissionRequest,
    db: Session = Depends(get_db),
):
    payment = provider.get_payment(db, payment_id)
    return provider.commit_or_rollback(db, lambda: provider.submit_payment(db, payment, payload))
