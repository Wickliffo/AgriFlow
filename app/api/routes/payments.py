# Batch 5 — payment API routes
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.payments import (
    PaymentInstructionCreate,
    PaymentInstructionRead,
    PaymentTransitionRequest,
)
from app.services import payments

router = APIRouter(prefix="/v1/payments", tags=["payments"])


@router.post("", response_model=PaymentInstructionRead, status_code=status.HTTP_201_CREATED)
def create_payment(payload: PaymentInstructionCreate, db: Session = Depends(get_db)):
    return payments.commit_or_rollback(db, lambda: payments.create_payment_instruction(db, payload))


@router.post("/{payment_id}/transitions", response_model=PaymentInstructionRead)
def transition_payment(
    payment_id: UUID,
    payload: PaymentTransitionRequest,
    db: Session = Depends(get_db),
):
    payment = payments.get_payment(db, payment_id)
    return payments.commit_or_rollback(
        db, lambda: payments.transition_payment(db, payment, payload)
    )
