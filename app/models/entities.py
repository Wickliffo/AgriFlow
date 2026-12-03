# Batch 3 — persistent domain and payment entities
from __future__ import annotations

import uuid
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class DeliveryStatus(StrEnum):
    RECORDED = "RECORDED"
    SETTLED = "SETTLED"
    CANCELLED = "CANCELLED"


class PaymentState(StrEnum):
    PENDING = "PENDING"
    SUBMITTED = "SUBMITTED"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    UNKNOWN = "UNKNOWN"
    REVERSED = "REVERSED"
    UNDER_REVIEW = "UNDER_REVIEW"


class EventProcessingStatus(StrEnum):
    PROCESSING = "PROCESSING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"


class JournalEntryStatus(StrEnum):
    POSTED = "POSTED"
    REVERSED = "REVERSED"


class ReconciliationExceptionStatus(StrEnum):
    OPEN = "OPEN"
    INVESTIGATING = "INVESTIGATING"
    RESOLVED = "RESOLVED"


class Farmer(Base, TimestampMixin):
    __tablename__ = "farmers"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    external_reference: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(160))
    phone_number: Mapped[str] = mapped_column(String(32))
    cooperative_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cooperatives.id"))
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    cooperative: Mapped[Cooperative | None] = relationship(back_populates="farmers")
    deliveries: Mapped[list[ProduceDelivery]] = relationship(back_populates="farmer")


class Cooperative(Base, TimestampMixin):
    __tablename__ = "cooperatives"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    external_reference: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160), unique=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    farmers: Mapped[list[Farmer]] = relationship(back_populates="cooperative")
    collection_centres: Mapped[list[CollectionCentre]] = relationship(back_populates="cooperative")


class CollectionCentre(Base, TimestampMixin):
    __tablename__ = "collection_centres"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    cooperative_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cooperatives.id"), index=True)
    external_reference: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160))
    location: Mapped[str | None] = mapped_column(String(255))
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    cooperative: Mapped[Cooperative] = relationship(back_populates="collection_centres")
    deliveries: Mapped[list[ProduceDelivery]] = relationship(back_populates="collection_centre")


class ProduceItem(Base, TimestampMixin):
    __tablename__ = "produce_items"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    unit: Mapped[str] = mapped_column(String(20))
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    pricing_rules: Mapped[list[PricingRule]] = relationship(back_populates="produce_item")
    delivery_lines: Mapped[list[DeliveryLine]] = relationship(back_populates="produce_item")


class PricingRule(Base, TimestampMixin):
    __tablename__ = "pricing_rules"
    __table_args__ = (
        CheckConstraint("unit_price >= 0", name="ck_pricing_rules_unit_price_nonnegative"),
        CheckConstraint(
            "deduction_rate >= 0 AND deduction_rate <= 1",
            name="ck_pricing_rules_deduction_rate_range",
        ),
        UniqueConstraint("produce_item_id", "version", name="uq_pricing_rules_item_version"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    produce_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("produce_items.id"), index=True)
    version: Mapped[int] = mapped_column(nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    deduction_rate: Mapped[Decimal] = mapped_column(
        Numeric(8, 6), default=Decimal("0"), nullable=False
    )
    effective_from: Mapped[str] = mapped_column(String(32))
    effective_to: Mapped[str | None] = mapped_column(String(32))
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    produce_item: Mapped[ProduceItem] = relationship(back_populates="pricing_rules")
    delivery_lines: Mapped[list[DeliveryLine]] = relationship(back_populates="pricing_rule")


class ProduceDelivery(Base, TimestampMixin):
    __tablename__ = "produce_deliveries"
    __table_args__ = (
        CheckConstraint("total_value >= 0", name="ck_deliveries_total_value_nonnegative"),
        Index("ix_deliveries_farmer_recorded", "farmer_id", "recorded_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    farmer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farmers.id"), index=True)
    collection_centre_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("collection_centres.id"), index=True
    )
    delivery_reference: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    recorded_at: Mapped[str] = mapped_column(String(32))
    total_value: Mapped[Decimal] = mapped_column(
        Numeric(18, 4), default=Decimal("0"), nullable=False
    )
    status: Mapped[DeliveryStatus] = mapped_column(
        Enum(DeliveryStatus, name="delivery_status"),
        default=DeliveryStatus.RECORDED,
        nullable=False,
    )

    farmer: Mapped[Farmer] = relationship(back_populates="deliveries")
    collection_centre: Mapped[CollectionCentre] = relationship(back_populates="deliveries")
    lines: Mapped[list[DeliveryLine]] = relationship(
        back_populates="delivery", cascade="all, delete-orphan"
    )
    payment_instructions: Mapped[list[PaymentInstruction]] = relationship(back_populates="delivery")


class DeliveryLine(Base):
    __tablename__ = "delivery_lines"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_delivery_lines_quantity_positive"),
        CheckConstraint(
            "gross_value >= 0 AND deduction_value >= 0 AND net_value >= 0",
            name="ck_delivery_lines_values_nonnegative",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    delivery_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("produce_deliveries.id"), index=True)
    produce_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("produce_items.id"), index=True)
    pricing_rule_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pricing_rules.id"), index=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    gross_value: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    deduction_value: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    net_value: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)

    delivery: Mapped[ProduceDelivery] = relationship(back_populates="lines")
    produce_item: Mapped[ProduceItem] = relationship(back_populates="delivery_lines")
    pricing_rule: Mapped[PricingRule] = relationship(back_populates="delivery_lines")


class CallbackInbox(Base, TimestampMixin):
    __tablename__ = "callback_inbox"
    __table_args__ = (UniqueConstraint("event_id", name="uq_callback_inbox_event_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    event_id: Mapped[str] = mapped_column(String(160), index=True)
    provider: Mapped[str] = mapped_column(String(40))
    event_type: Mapped[str] = mapped_column(String(80))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    processed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text)


class OutboxEvent(Base, TimestampMixin):
    __tablename__ = "outbox_events"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    event_type: Mapped[str] = mapped_column(String(100), index=True)
    aggregate_type: Mapped[str] = mapped_column(String(80))
    aggregate_id: Mapped[str] = mapped_column(String(160), index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    published_at: Mapped[str | None] = mapped_column(String(32))
    attempts: Mapped[int] = mapped_column(default=0, nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text)


class PaymentInstruction(Base, TimestampMixin):
    __tablename__ = "payment_instructions"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_payment_instructions_amount_positive"),
        UniqueConstraint("idempotency_key", name="uq_payment_instructions_idempotency_key"),
        UniqueConstraint("delivery_id", name="uq_payment_instructions_delivery_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    delivery_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("produce_deliveries.id"), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(160), index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="KES", nullable=False)
    recipient_phone: Mapped[str] = mapped_column(String(32))
    state: Mapped[PaymentState] = mapped_column(
        Enum(PaymentState, name="payment_state"), default=PaymentState.PENDING, nullable=False
    )
    provider_reference: Mapped[str | None] = mapped_column(String(160), index=True)

    delivery: Mapped[ProduceDelivery] = relationship(back_populates="payment_instructions")
    attempts: Mapped[list[PaymentAttempt]] = relationship(
        back_populates="payment_instruction", cascade="all, delete-orphan"
    )
    transitions: Mapped[list[PaymentTransition]] = relationship(
        back_populates="payment_instruction", cascade="all, delete-orphan"
    )


class PaymentAttempt(Base, TimestampMixin):
    __tablename__ = "payment_attempts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    payment_instruction_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payment_instructions.id"), index=True
    )
    attempt_number: Mapped[int] = mapped_column(nullable=False)
    state: Mapped[PaymentState] = mapped_column(
        Enum(PaymentState, name="payment_attempt_state"), nullable=False
    )
    provider_reference: Mapped[str | None] = mapped_column(String(160), index=True)
    error_code: Mapped[str | None] = mapped_column(String(80))
    error_message: Mapped[str | None] = mapped_column(Text)

    payment_instruction: Mapped[PaymentInstruction] = relationship(back_populates="attempts")


class PaymentTransition(Base):
    __tablename__ = "payment_transitions"
    __table_args__ = (
        UniqueConstraint(
            "payment_instruction_id",
            "sequence_number",
            name="uq_payment_transitions_payment_sequence",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    payment_instruction_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payment_instructions.id"), index=True
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    from_state: Mapped[PaymentState | None] = mapped_column(
        Enum(PaymentState, name="transition_from_state")
    )
    to_state: Mapped[PaymentState] = mapped_column(Enum(PaymentState, name="transition_to_state"))
    reason: Mapped[str] = mapped_column(String(255))
    actor: Mapped[str] = mapped_column(String(80))

    payment_instruction: Mapped[PaymentInstruction] = relationship(back_populates="transitions")


class EventProcessingHistory(Base, TimestampMixin):
    __tablename__ = "event_processing_history"
    __table_args__ = (UniqueConstraint("event_id", name="uq_event_processing_history_event_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    event_id: Mapped[str] = mapped_column(String(160), index=True)
    event_type: Mapped[str] = mapped_column(String(100))
    status: Mapped[EventProcessingStatus] = mapped_column(
        Enum(EventProcessingStatus, name="event_processing_status"), nullable=False
    )
    attempts: Mapped[int] = mapped_column(default=0, nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text)
    processed_at: Mapped[str | None] = mapped_column(String(32))


class JournalEntry(Base):
    __tablename__ = "journal_entries"
    __table_args__ = (
        UniqueConstraint("entry_reference", name="uq_journal_entries_entry_reference"),
        CheckConstraint("status IN ('POSTED', 'REVERSED')", name="ck_journal_entries_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    entry_reference: Mapped[str] = mapped_column(String(160), index=True)
    source_type: Mapped[str] = mapped_column(String(80), index=True)
    source_id: Mapped[str] = mapped_column(String(160), index=True)
    description: Mapped[str] = mapped_column(String(255))
    status: Mapped[JournalEntryStatus] = mapped_column(
        Enum(JournalEntryStatus, name="journal_entry_status"),
        default=JournalEntryStatus.POSTED,
        nullable=False,
    )
    reversal_of_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("journal_entries.id"))
    posted_at: Mapped[str] = mapped_column(String(32))

    lines: Mapped[list[JournalLine]] = relationship(
        back_populates="entry", cascade="all, delete-orphan"
    )


class JournalLine(Base):
    __tablename__ = "journal_lines"
    __table_args__ = (
        CheckConstraint(
            "debit >= 0 AND credit >= 0",
            name="ck_journal_lines_nonnegative",
        ),
        CheckConstraint(
            "NOT (debit > 0 AND credit > 0)",
            name="ck_journal_lines_one_side",
        ),
        CheckConstraint(
            "debit > 0 OR credit > 0",
            name="ck_journal_lines_nonzero_side",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )

    journal_entry_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("journal_entries.id"),
        index=True,
    )

    account_code: Mapped[str] = mapped_column(
        String(80),
        index=True,
    )

    debit: Mapped[Decimal] = mapped_column(
        Numeric(18, 4),
        default=Decimal("0"),
        nullable=False,
    )

    credit: Mapped[Decimal] = mapped_column(
        Numeric(18, 4),
        default=Decimal("0"),
        nullable=False,
    )

    memo: Mapped[str | None] = mapped_column(String(255))

    entry: Mapped[JournalEntry] = relationship(
        back_populates="lines",
    )


class ReconciliationRun(Base, TimestampMixin):
    __tablename__ = "reconciliation_runs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    status: Mapped[str] = mapped_column(String(40), default="COMPLETED", nullable=False)
    checked_deliveries: Mapped[int] = mapped_column(default=0, nullable=False)
    checked_payments: Mapped[int] = mapped_column(default=0, nullable=False)
    exception_count: Mapped[int] = mapped_column(default=0, nullable=False)
    completed_at: Mapped[str | None] = mapped_column(String(32))

    exceptions: Mapped[list[ReconciliationException]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class ReconciliationException(Base):
    __tablename__ = "reconciliation_exceptions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    reconciliation_run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reconciliation_runs.id"), index=True
    )
    exception_type: Mapped[str] = mapped_column(String(80), index=True)
    status: Mapped[ReconciliationExceptionStatus] = mapped_column(
        Enum(ReconciliationExceptionStatus, name="reconciliation_exception_status"),
        default=ReconciliationExceptionStatus.OPEN,
        nullable=False,
    )
    source_type: Mapped[str] = mapped_column(String(80))
    source_id: Mapped[str] = mapped_column(String(160))
    evidence: Mapped[dict[str, Any]] = mapped_column(JSON)
    explanation: Mapped[str] = mapped_column(Text)

    run: Mapped[ReconciliationRun] = relationship(back_populates="exceptions")
