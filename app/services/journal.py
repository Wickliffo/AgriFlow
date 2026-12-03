# Batch 9 — balanced settlement journal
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


def _balanced(lines: list[tuple[str, Decimal, Decimal, str]]) -> bool:
    debit = sum((line[1] for line in lines), Decimal("0"))
    credit = sum((line[2] for line in lines), Decimal("0"))
    return debit == credit and debit > Decimal("0")


def post_entry(
    db: Session,
    *,
    entry_reference: str,
    source_type: str,
    source_id: UUID | str,
    description: str,
    lines: list[tuple[str, Decimal, Decimal, str]],
) -> JournalEntry:
    existing = db.scalar(
        select(JournalEntry).where(JournalEntry.entry_reference == entry_reference)
    )
    if existing:
        return existing
    if not _balanced(lines):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="journal_not_balanced"
        )
    entry = JournalEntry(
        entry_reference=entry_reference,
        source_type=source_type,
        source_id=str(source_id),
        description=description,
        status=JournalEntryStatus.POSTED,
        posted_at=datetime.now(UTC).isoformat(),
    )
    entry.lines = [
        JournalLine(account_code=account, debit=debit, credit=credit, memo=memo)
        for account, debit, credit, memo in lines
    ]
    db.add(entry)
    db.flush()
    return entry


def post_delivery_obligation(db: Session, delivery: ProduceDelivery) -> JournalEntry:
    return post_entry(
        db,
        entry_reference=f"DELIVERY-{delivery.id}",
        source_type="delivery",
        source_id=delivery.id,
        description="Recognize agricultural delivery settlement obligation",
        lines=[
            ("SETTLEMENT_EXPENSE", delivery.total_value, Decimal("0"), "Delivery obligation"),
            ("FARMER_PAYABLE", Decimal("0"), delivery.total_value, "Amount payable to farmer"),
        ],
    )


def post_payment_success(db: Session, payment: PaymentInstruction) -> JournalEntry:
    if payment.state != PaymentState.SUCCEEDED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="only_confirmed_payment_can_be_posted",
        )
    return post_entry(
        db,
        entry_reference=f"PAYMENT-{payment.id}",
        source_type="payment",
        source_id=payment.id,
        description="Record confirmed farmer payment settlement",
        lines=[
            ("FARMER_PAYABLE", payment.amount, Decimal("0"), "Reduce farmer payable"),
            ("CASH", Decimal("0"), payment.amount, "Record cash settlement"),
        ],
    )


def commit_or_rollback(db: Session, operation):
    try:
        result = operation()
        db.commit()
        db.refresh(result)
        return result
    except Exception:
        db.rollback()
        raise
