# Batch 5 — payment state machine and idempotency

from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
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
    PaymentState.PENDING: {
        PaymentState.SUBMITTED,
        PaymentState.FAILED,
    },
    PaymentState.SUBMITTED: {
        PaymentState.ACKNOWLEDGED,
        PaymentState.FAILED,
        PaymentState.UNKNOWN,
    },
    PaymentState.ACKNOWLEDGED: {
        PaymentState.SUCCEEDED,
        PaymentState.FAILED,
        PaymentState.UNKNOWN,
    },
    PaymentState.SUCCEEDED: {
        PaymentState.REVERSED,
    },
    PaymentState.FAILED: set(),
    PaymentState.UNKNOWN: {
        PaymentState.UNDER_REVIEW,
    },
    PaymentState.REVERSED: set(),
    PaymentState.UNDER_REVIEW: {
        PaymentState.SUCCEEDED,
        PaymentState.FAILED,
        PaymentState.REVERSED,
    },
}


def get_payment(db: Session, payment_id: UUID) -> PaymentInstruction:
    payment = db.get(PaymentInstruction, payment_id)

    if payment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="payment_not_found",
        )

    return payment


def create_payment_instruction(
    db: Session,
    payload: PaymentInstructionCreate,
) -> PaymentInstruction:
    currency = payload.currency.upper()

    # Idempotency means the same key and same request return the
    # original payment. Reusing the key for a different request is a conflict.
    existing = db.scalar(
        select(PaymentInstruction).where(
            PaymentInstruction.idempotency_key == payload.idempotency_key
        )
    )

    if existing is not None:
        requested_phone = payload.recipient_phone

        if (
            existing.delivery_id != payload.delivery_id
            or existing.currency != currency
            or existing.recipient_phone != requested_phone
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="idempotency_key_reused_with_different_request",
            )

        return existing

    delivery = db.get(ProduceDelivery, payload.delivery_id)

    if delivery is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="delivery_not_found",
        )

    # A delivery can have only one payment instruction.
    existing_delivery_payment = db.scalar(
        select(PaymentInstruction).where(PaymentInstruction.delivery_id == delivery.id)
    )

    if existing_delivery_payment is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="payment_instruction_already_exists_for_delivery",
        )

    farmer = db.get(Farmer, delivery.farmer_id)

    if farmer is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="delivery_farmer_missing",
        )

    if delivery.total_value <= Decimal("0"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="delivery_has_no_value",
        )

    recipient_phone = payload.recipient_phone or farmer.phone_number

    payment = PaymentInstruction(
        delivery_id=delivery.id,
        idempotency_key=payload.idempotency_key,
        amount=delivery.total_value,
        currency=currency,
        recipient_phone=recipient_phone,
        state=PaymentState.PENDING,
    )

    payment.transitions.append(
        PaymentTransition(
            sequence_number=1,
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
    db: Session,
    payment: PaymentInstruction,
    request: PaymentTransitionRequest,
) -> PaymentInstruction:
    # Lock the parent row to serialize transitions for this payment.
    payment = db.scalar(
        select(PaymentInstruction)
        .where(PaymentInstruction.id == payment.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if payment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="payment_instruction_not_found",
        )

    current = PaymentState(payment.state)
    target = PaymentState(request.to_state)

    if target not in ALLOWED_TRANSITIONS[current]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"invalid_payment_transition:{current.value}->{target.value}",
        )

    # An UNKNOWN payment must first enter manual/controlled review.
    if current == PaymentState.UNKNOWN and target != PaymentState.UNDER_REVIEW:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="unknown_requires_review",
        )

    if target == PaymentState.SUBMITTED:
        # A new attempt is created only when a submission is actually made.
        attempt_number = (
            max(
                (attempt.attempt_number for attempt in payment.attempts),
                default=0,
            )
            + 1
        )

        payment.attempts.append(
            PaymentAttempt(
                attempt_number=attempt_number,
                state=PaymentState.SUBMITTED,
                provider_reference=request.provider_reference,
            )
        )

    elif payment.attempts:
        # Update the latest attempt, not an arbitrary relationship-list item.
        latest_attempt = max(
            payment.attempts,
            key=lambda attempt: attempt.attempt_number,
        )

        latest_attempt.state = target

        if request.provider_reference:
            latest_attempt.provider_reference = request.provider_reference

    payment.state = target

    if request.provider_reference:
        payment.provider_reference = request.provider_reference

    last_sequence = db.scalar(
        select(func.coalesce(func.max(PaymentTransition.sequence_number), 0)).where(
            PaymentTransition.payment_instruction_id == payment.id
        )
    )

    payment.transitions.append(
        PaymentTransition(
            sequence_number=last_sequence + 1,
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
