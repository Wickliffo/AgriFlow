# Batch 7 — callback ingestion and deduplication

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    CallbackInbox,
    OutboxEvent,
    PaymentInstruction,
    PaymentState,
)
from app.schemas.callbacks import CallbackRequest
from app.schemas.payments import PaymentTransitionRequest
from app.services import payments


def ingest_callback(
    db: Session,
    provider_name: str,
    event_type: str,
    request: CallbackRequest,
) -> dict[str, object | None]:
    existing = db.scalar(select(CallbackInbox).where(CallbackInbox.event_id == request.event_id))
    if existing:
        payment = None
        if request.payment_id:
            payment = db.get(PaymentInstruction, request.payment_id)
        return {
            "event_id": request.event_id,
            "accepted": True,
            "duplicate": True,
            "matched": payment is not None,
            "payment_state": payment.state if payment else None,
            "detail": "duplicate_callback_ignored",
        }

    payload = dict(request.payload)
    payload.update(
        {
            "event_id": request.event_id,
            "provider": provider_name,
            "event_type": event_type,
            "payment_id": str(request.payment_id) if request.payment_id else None,
            "provider_reference": request.provider_reference,
            "result": request.result,
            "reason": request.reason,
        }
    )
    inbox = CallbackInbox(
        event_id=request.event_id,
        provider=provider_name,
        event_type=event_type,
        payload=payload,
    )
    db.add(inbox)
    db.flush()

    payment = None
    if request.payment_id:
        payment = db.get(PaymentInstruction, request.payment_id)
    if payment is None and request.provider_reference:
        payment = db.scalar(
            select(PaymentInstruction).where(
                PaymentInstruction.provider_reference == request.provider_reference
            )
        )
    if payment is None:
        inbox.error_message = "unmatched_payment"
        return {
            "event_id": request.event_id,
            "accepted": True,
            "duplicate": False,
            "matched": False,
            "payment_state": None,
            "detail": "callback_recorded_unmatched",
        }

    target = None
    if event_type == "timeout":
        target = PaymentState.UNKNOWN
    elif request.result == "SUCCEEDED":
        target = PaymentState.SUCCEEDED
    elif request.result == "FAILED":
        target = PaymentState.FAILED
    else:
        inbox.error_message = "unsupported_callback_result"

    if target is not None:
        try:
            payments.transition_payment(
                db,
                payment,
                PaymentTransitionRequest(
                    to_state=target,
                    reason=request.reason or f"provider_{event_type}_callback",
                    actor=f"callback:{provider_name}",
                    provider_reference=request.provider_reference,
                ),
            )
            inbox.processed = True
            db.add(
                OutboxEvent(
                    event_type=f"payment.{target.value.lower()}",
                    aggregate_type="payment_instruction",
                    aggregate_id=str(payment.id),
                    payload={
                        "payment_id": str(payment.id),
                        "state": target.value,
                        "callback_event_id": request.event_id,
                    },
                )
            )
        except HTTPException as exc:
            inbox.error_message = str(exc.detail)
            return {
                "event_id": request.event_id,
                "accepted": True,
                "duplicate": False,
                "matched": True,
                "payment_state": payment.state,
                "detail": f"callback_recorded_not_applied:{exc.detail}",
            }

    return {
        "event_id": request.event_id,
        "accepted": True,
        "duplicate": False,
        "matched": True,
        "payment_state": payment.state,
        "detail": "callback_processed" if inbox.processed else "callback_recorded",
    }


def commit_or_rollback(db: Session, operation):
    try:
        result = operation()
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise
