# Batch 5 — payment state machine and idempotency
from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Farmer,
    PaymentAttempt,
    PaymentInstruction,
    PaymentState,
    PaymentTransition,
    ProduceDelivery,
)
from app.schemas.payments import PaymentInstructionCreate, PaymentTransitionRequest

ALLOWED_TRANSITIONS: dict[PaymentState, set[PaymentState]] = {
    PaymentState.PENDING: {PaymentState.SUBMITTED, PaymentState.FAILED},
    PaymentState.SUBMITTED: {
        PaymentState.ACKNOWLEDGED,
        PaymentState.FAILED,
        PaymentState.UNKNOWN,
    },
    PaymentState.ACKNOWLEDGED: {PaymentState.SUCCEEDED, PaymentState.FAILED, PaymentState.UNKNOWN},
    PaymentState.SUCCEEDED: {PaymentState.REVERSED},
    PaymentState.FAILED: set(),
    PaymentState.UNKNOWN: {PaymentState.UNDER_REVIEW},
    PaymentState.REVERSED: set(),
    PaymentState.UNDER_REVIEW: {PaymentState.SUCCEEDED, PaymentState.FAILED, PaymentState.REVERSED},
}


def get_payment(db: Session, payment_id: UUID) -> PaymentInstruction:
    payment = db.get(PaymentInstruction, payment_id)
    if payment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="payment_not_found")
    return payment


def create_payment_instruction(
    db: Session, payload: PaymentInstructionCreate
) -> PaymentInstruction:
    existing = db.scalar(
        select(PaymentInstruction).where(
            PaymentInstruction.idempotency_key == payload.idempotency_key
        )
    )
    if existing:
        return existing

    delivery = db.get(ProduceDelivery, payload.delivery_id)
    if delivery is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="delivery_not_found")
    farmer = db.get(Farmer, delivery.farmer_id)
    if farmer is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="delivery_farmer_missing"
        )
    if delivery.total_value <= Decimal("0"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="delivery_has_no_value"
        )

    payment = PaymentInstruction(
        delivery_id=delivery.id,
        idempotency_key=payload.idempotency_key,
        amount=delivery.total_value,
        currency=payload.currency.upper(),
        recipient_phone=payload.recipient_phone or farmer.phone_number,
        state=PaymentState.PENDING,
    )
    payment.transitions.append(
        PaymentTransition(
            from_state=None,
            to_state=PaymentState.PENDING,
            reason="payment_instruction_created",
            actor="system",
        )
    )
    db.add(payment)
    db.flush()
    return payment


def transition_payment(
    db: Session, payment: PaymentInstruction, request: PaymentTransitionRequest
) -> PaymentInstruction:
    current = PaymentState(payment.state)
    target = PaymentState(request.to_state)
    if target not in ALLOWED_TRANSITIONS[current]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"invalid_payment_transition:{current}->{target}",
        )
    if current == PaymentState.UNKNOWN and target != PaymentState.UNDER_REVIEW:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="unknown_requires_review")

    if target == PaymentState.SUBMITTED:
        attempt_number = len(payment.attempts) + 1
        payment.attempts.append(
            PaymentAttempt(
                attempt_number=attempt_number,
                state=PaymentState.SUBMITTED,
            )
        )
    elif payment.attempts:
        payment.attempts[-1].state = target
        if request.provider_reference:
            payment.attempts[-1].provider_reference = request.provider_reference

    payment.state = target
    if request.provider_reference:
        payment.provider_reference = request.provider_reference
    payment.transitions.append(
        PaymentTransition(
            from_state=current,
            to_state=target,
            reason=request.reason,
            actor=request.actor,
        )
    )
    db.flush()
    return payment


def commit_or_rollback(db: Session, operation):
    try:
        result = operation()
        db.commit()
        db.refresh(result)
        return result
    except Exception:
        db.rollback()
        raise
