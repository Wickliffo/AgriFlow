# Batch 9 — explainable reconciliation engine
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    JournalEntry,
    PaymentInstruction,
    PaymentState,
    ProduceDelivery,
    ReconciliationException,
    ReconciliationRun,
)


def run_reconciliation(db: Session) -> ReconciliationRun:
    deliveries = db.scalars(select(ProduceDelivery).order_by(ProduceDelivery.created_at)).all()
    payments = db.scalars(select(PaymentInstruction)).all()
    run = ReconciliationRun(
        status="RUNNING",
        checked_deliveries=len(deliveries),
        checked_payments=len(payments),
    )
    db.add(run)
    db.flush()
    payments_by_delivery = {payment.delivery_id: payment for payment in payments}
    for delivery in deliveries:
        payment = payments_by_delivery.get(delivery.id)
        if payment is None:
            run.exceptions.append(
                ReconciliationException(
                    exception_type="UNPAID_SETTLEMENT",
                    source_type="delivery",
                    source_id=str(delivery.id),
                    evidence={"delivery_value": str(delivery.total_value)},
                    explanation="Delivery has a settlement value but no payment instruction.",
                )
            )
            continue
        if payment.amount != delivery.total_value:
            run.exceptions.append(
                ReconciliationException(
                    exception_type="AMOUNT_MISMATCH",
                    source_type="payment",
                    source_id=str(payment.id),
                    evidence={
                        "delivery_value": str(delivery.total_value),
                        "payment_amount": str(payment.amount),
                    },
                    explanation=(
                        "Payment instruction amount differs from delivery settlement value."
                    ),
                )
            )
        if payment.state != PaymentState.SUCCEEDED:
            run.exceptions.append(
                ReconciliationException(
                    exception_type="PAYMENT_NOT_CONFIRMED",
                    source_type="payment",
                    source_id=str(payment.id),
                    evidence={"payment_state": payment.state.value},
                    explanation="Payment has not reached confirmed success.",
                )
            )
        elif (
            db.scalar(
                select(JournalEntry).where(
                    JournalEntry.source_type == "payment",
                    JournalEntry.source_id == str(payment.id),
                )
            )
            is None
        ):
            run.exceptions.append(
                ReconciliationException(
                    exception_type="MISSING_PAYMENT_JOURNAL",
                    source_type="payment",
                    source_id=str(payment.id),
                    evidence={"payment_state": payment.state.value},
                    explanation="Confirmed payment has no corresponding payment journal entry.",
                )
            )
    run.status = "COMPLETED"
    run.exception_count = len(run.exceptions)
    run.completed_at = datetime.now(UTC).isoformat()
    db.flush()
    return run


def commit_or_rollback(db: Session, operation):
    try:
        result = operation()
        db.commit()
        db.refresh(result)
        return result
    except Exception:
        db.rollback()
        raise
