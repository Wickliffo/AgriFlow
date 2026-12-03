# Batch 9 — explainable financial reconciliation engine

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    JournalEntry,
    JournalEntryStatus,
    PaymentInstruction,
    PaymentState,
    ProduceDelivery,
    ReconciliationException,
    ReconciliationRun,
)

ZERO = Decimal("0")


def _add_exception(
    run: ReconciliationRun,
    *,
    exception_type: str,
    source_type: str,
    source_id: str,
    evidence: dict,
    explanation: str,
) -> None:
    run.exceptions.append(
        ReconciliationException(
            exception_type=exception_type,
            source_type=source_type,
            source_id=source_id,
            evidence=evidence,
            explanation=explanation,
        )
    )


def _journal_totals(entry: JournalEntry) -> tuple[Decimal, Decimal]:
    debit_total = sum(
        (Decimal(line.debit) for line in entry.lines),
        ZERO,
    )
    credit_total = sum(
        (Decimal(line.credit) for line in entry.lines),
        ZERO,
    )

    return debit_total, credit_total


def _journal_is_valid(
    entry: JournalEntry,
    expected_amount: Decimal,
) -> tuple[bool, dict]:
    debit_total, credit_total = _journal_totals(entry)

    evidence = {
        "journal_id": str(entry.id),
        "journal_status": entry.status.value,
        "expected_amount": str(expected_amount),
        "debit_total": str(debit_total),
        "credit_total": str(credit_total),
    }

    valid = (
        entry.status == JournalEntryStatus.POSTED
        and debit_total == credit_total
        and debit_total == expected_amount
        and credit_total == expected_amount
        and bool(entry.lines)
    )

    return valid, evidence


def run_reconciliation(db: Session) -> ReconciliationRun:
    deliveries = db.scalars(select(ProduceDelivery).order_by(ProduceDelivery.created_at)).all()

    payment_records = db.scalars(select(PaymentInstruction)).all()

    payments_by_delivery = {payment.delivery_id: payment for payment in payment_records}

    run = ReconciliationRun(
        status="RUNNING",
        checked_deliveries=len(deliveries),
        checked_payments=len(payment_records),
    )

    db.add(run)
    db.flush()

    delivery_ids = {delivery.id for delivery in deliveries}

    # Check every delivery against its payment instruction.
    for delivery in deliveries:
        payment = payments_by_delivery.get(delivery.id)

        if payment is None:
            _add_exception(
                run,
                exception_type="UNPAID_SETTLEMENT",
                source_type="delivery",
                source_id=str(delivery.id),
                evidence={
                    "delivery_value": str(delivery.total_value),
                },
                explanation=("Delivery has a settlement value but no payment instruction."),
            )
            continue

        expected_amount = Decimal(delivery.total_value)
        actual_amount = Decimal(payment.amount)

        if actual_amount != expected_amount:
            _add_exception(
                run,
                exception_type="AMOUNT_MISMATCH",
                source_type="payment",
                source_id=str(payment.id),
                evidence={
                    "delivery_value": str(expected_amount),
                    "payment_amount": str(actual_amount),
                },
                explanation=("Payment instruction amount differs from delivery settlement value."),
            )

        payment_state = PaymentState(payment.state)

        if payment_state in {
            PaymentState.PENDING,
            PaymentState.SUBMITTED,
            PaymentState.ACKNOWLEDGED,
            PaymentState.UNKNOWN,
            PaymentState.UNDER_REVIEW,
            PaymentState.FAILED,
        }:
            _add_exception(
                run,
                exception_type="PAYMENT_NOT_CONFIRMED",
                source_type="payment",
                source_id=str(payment.id),
                evidence={
                    "payment_state": payment_state.value,
                },
                explanation=(
                    "Payment has not reached confirmed success. "
                    "No completed cash settlement is assumed."
                ),
            )
            continue

        original = db.scalar(
            select(JournalEntry).where(JournalEntry.entry_reference == f"PAYMENT-{payment.id}")
        )

        if original is None:
            _add_exception(
                run,
                exception_type="MISSING_PAYMENT_JOURNAL",
                source_type="payment",
                source_id=str(payment.id),
                evidence={
                    "payment_state": payment_state.value,
                },
                explanation=("Payment has no corresponding original payment journal entry."),
            )
            continue

        if payment_state == PaymentState.SUCCEEDED:
            valid, evidence = _journal_is_valid(
                original,
                expected_amount,
            )

            if not valid:
                _add_exception(
                    run,
                    exception_type="INVALID_PAYMENT_JOURNAL",
                    source_type="payment",
                    source_id=str(payment.id),
                    evidence=evidence,
                    explanation=(
                        "Payment journal is missing, not posted, unbalanced "
                        "or does not equal the confirmed payment amount."
                    ),
                )

        elif payment_state == PaymentState.REVERSED:
            if original.status != JournalEntryStatus.REVERSED:
                _add_exception(
                    run,
                    exception_type="ORIGINAL_JOURNAL_NOT_REVERSED",
                    source_type="payment",
                    source_id=str(payment.id),
                    evidence={
                        "original_journal_id": str(original.id),
                        "original_journal_status": original.status.value,
                    },
                    explanation=(
                        "Payment is reversed but its original journal has not been marked reversed."
                    ),
                )

            reversal = db.scalar(
                select(JournalEntry).where(
                    JournalEntry.entry_reference == f"PAYMENT-REVERSAL-{payment.id}"
                )
            )

            if reversal is None:
                _add_exception(
                    run,
                    exception_type="MISSING_PAYMENT_REVERSAL_JOURNAL",
                    source_type="payment",
                    source_id=str(payment.id),
                    evidence={
                        "payment_state": payment_state.value,
                        "original_journal_id": str(original.id),
                    },
                    explanation=("Reversed payment has no corresponding reversal journal."),
                )
            else:
                valid, evidence = _journal_is_valid(
                    reversal,
                    expected_amount,
                )

                if not valid or reversal.reversal_of_id != original.id:
                    evidence["reversal_of_id"] = (
                        str(reversal.reversal_of_id) if reversal.reversal_of_id else None
                    )

                    _add_exception(
                        run,
                        exception_type="INVALID_PAYMENT_REVERSAL_JOURNAL",
                        source_type="payment",
                        source_id=str(payment.id),
                        evidence=evidence,
                        explanation=(
                            "Payment reversal journal is not correctly balanced, "
                            "valued, posted or linked to its original journal."
                        ),
                    )

    # Check for payment records that do not map to a delivery in this run.
    for payment in payment_records:
        if payment.delivery_id not in delivery_ids:
            _add_exception(
                run,
                exception_type="ORPHAN_PAYMENT",
                source_type="payment",
                source_id=str(payment.id),
                evidence={
                    "delivery_id": str(payment.delivery_id),
                    "payment_amount": str(payment.amount),
                },
                explanation=(
                    "Payment instruction does not reference a delivery "
                    "included in the reconciliation run."
                ),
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
