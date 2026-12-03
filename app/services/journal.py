# Batch 9 — balanced settlement journal and reversals

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    JournalEntry,
    JournalEntryStatus,
    JournalLine,
    PaymentInstruction,
    PaymentState,
    ProduceDelivery,
)

ZERO = Decimal("0")


def _balanced(lines: list[tuple[str, Decimal, Decimal, str]]) -> bool:
    if not lines:
        return False

    debit_total = ZERO
    credit_total = ZERO

    for account, debit, credit, _memo in lines:
        if not account or not account.strip():
            return False

        debit = Decimal(debit)
        credit = Decimal(credit)

        if debit < ZERO or credit < ZERO:
            return False

        # Every journal line must contain exactly one positive side.
        if (debit > ZERO) == (credit > ZERO):
            return False

        debit_total += debit
        credit_total += credit

    return debit_total == credit_total and debit_total > ZERO


def post_entry(
    db: Session,
    *,
    entry_reference: str,
    source_type: str,
    source_id: UUID | str,
    description: str,
    lines: list[tuple[str, Decimal, Decimal, str]],
    reversal_of_id: UUID | None = None,
) -> JournalEntry:
    existing = db.scalar(
        select(JournalEntry).where(JournalEntry.entry_reference == entry_reference)
    )

    if existing is not None:
        return existing

    if not _balanced(lines):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="journal_not_balanced_or_invalid_lines",
        )

    entry = JournalEntry(
        entry_reference=entry_reference,
        source_type=source_type,
        source_id=str(source_id),
        description=description,
        status=JournalEntryStatus.POSTED,
        reversal_of_id=reversal_of_id,
        posted_at=datetime.now(UTC).isoformat(),
    )

    entry.lines = [
        JournalLine(
            account_code=account.strip(),
            debit=Decimal(debit),
            credit=Decimal(credit),
            memo=memo,
        )
        for account, debit, credit, memo in lines
    ]

    db.add(entry)
    db.flush()

    return entry


def post_delivery_obligation(
    db: Session,
    delivery: ProduceDelivery,
) -> JournalEntry:
    amount = Decimal(delivery.total_value)

    return post_entry(
        db,
        entry_reference=f"DELIVERY-{delivery.id}",
        source_type="delivery",
        source_id=delivery.id,
        description="Recognize agricultural delivery settlement obligation",
        lines=[
            (
                "SETTLEMENT_EXPENSE",
                amount,
                ZERO,
                "Delivery obligation",
            ),
            (
                "FARMER_PAYABLE",
                ZERO,
                amount,
                "Amount payable to farmer",
            ),
        ],
    )


def post_payment_success(
    db: Session,
    payment: PaymentInstruction,
) -> JournalEntry:
    if payment.state != PaymentState.SUCCEEDED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="only_confirmed_payment_can_be_posted",
        )

    amount = Decimal(payment.amount)

    return post_entry(
        db,
        entry_reference=f"PAYMENT-{payment.id}",
        source_type="payment",
        source_id=payment.id,
        description="Record confirmed farmer payment settlement",
        lines=[
            (
                "FARMER_PAYABLE",
                amount,
                ZERO,
                "Reduce farmer payable",
            ),
            (
                "CASH",
                ZERO,
                amount,
                "Record cash settlement",
            ),
        ],
    )


def post_payment_reversal(
    db: Session,
    payment: PaymentInstruction,
) -> JournalEntry:
    if payment.state != PaymentState.REVERSED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="payment_must_be_reversed_before_reversal_journal",
        )

    original = db.scalar(
        select(JournalEntry).where(JournalEntry.entry_reference == f"PAYMENT-{payment.id}")
    )

    if original is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="original_payment_journal_not_found",
        )

    reversal_reference = f"PAYMENT-REVERSAL-{payment.id}"

    existing_reversal = db.scalar(
        select(JournalEntry).where(JournalEntry.entry_reference == reversal_reference)
    )

    if existing_reversal is not None:
        return existing_reversal

    if original.status != JournalEntryStatus.POSTED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="original_journal_is_not_posted",
        )

    if not original.lines:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="original_journal_has_no_lines",
        )

    reversal_lines = [
        (
            line.account_code,
            Decimal(line.credit),
            Decimal(line.debit),
            f"Reversal: {line.memo or line.account_code}",
        )
        for line in original.lines
    ]

    reversal = post_entry(
        db,
        entry_reference=reversal_reference,
        source_type="payment_reversal",
        source_id=payment.id,
        description="Reverse confirmed farmer payment settlement",
        lines=reversal_lines,
        reversal_of_id=original.id,
    )

    original.status = JournalEntryStatus.REVERSED
    db.flush()

    return reversal


def commit_or_rollback(db: Session, operation):
    try:
        result = operation()
        db.commit()
        db.refresh(result)
        return result

    except Exception:
        db.rollback()
        raise
