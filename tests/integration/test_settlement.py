# Batch 9 — settlement and reconciliation tests
from decimal import Decimal

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.models import (
    Base,
    CollectionCentre,
    Cooperative,
    Farmer,
    JournalEntry,
    PaymentInstruction,
    PaymentState,
    ProduceDelivery,
    ReconciliationException,
)
from app.services.journal import post_delivery_obligation, post_payment_success
from app.services.reconciliation import run_reconciliation


def make_delivery(session: Session, reference: str = "SETTLE-DELIVERY") -> ProduceDelivery:
    cooperative = Cooperative(external_reference=f"{reference}-COOP", name=f"{reference} Coop")
    farmer = Farmer(
        external_reference=f"{reference}-FARM",
        full_name="Settlement Farmer",
        phone_number="+254700000020",
        cooperative=cooperative,
    )
    centre = CollectionCentre(
        external_reference=f"{reference}-CENTRE",
        name=f"{reference} Centre",
        cooperative=cooperative,
    )
    delivery = ProduceDelivery(
        farmer=farmer,
        collection_centre=centre,
        delivery_reference=reference,
        recorded_at="2026-01-01T00:00:00+00:00",
        total_value=Decimal("250"),
    )
    session.add(delivery)
    session.flush()
    return delivery


def test_journal_is_balanced_and_idempotent() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        delivery = make_delivery(session)
        first = post_delivery_obligation(session, delivery)
        second = post_delivery_obligation(session, delivery)
        session.commit()

        assert first.id == second.id
        assert sum(line.debit for line in first.lines) == sum(
            line.credit for line in first.lines
        )
        assert len(session.scalars(select(JournalEntry)).all()) == 1


def test_reconciliation_classifies_unpaid_delivery() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        delivery = make_delivery(session, "UNPAID-DELIVERY")
        run = run_reconciliation(session)
        session.commit()

        assert run.checked_deliveries == 1
        assert run.exception_count == 1
        exception = session.scalar(select(ReconciliationException))
        assert exception is not None
        assert exception.exception_type == "UNPAID_SETTLEMENT"
        assert exception.source_id == str(delivery.id)


def test_confirmed_payment_can_post_settlement_journal() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        delivery = make_delivery(session, "PAID-DELIVERY")
        payment = PaymentInstruction(
            delivery=delivery,
            idempotency_key="paid-settlement-key",
            amount=delivery.total_value,
            currency="KES",
            recipient_phone=delivery.farmer.phone_number,
            state=PaymentState.SUCCEEDED,
        )
        session.add(payment)
        session.flush()
        entry = post_payment_success(session, payment)
        session.commit()

        assert entry.source_type == "payment"
        assert sum(line.debit for line in entry.lines) == sum(
            line.credit for line in entry.lines
        )
