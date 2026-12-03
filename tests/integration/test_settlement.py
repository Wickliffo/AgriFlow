# Batch 9 — settlement journal and reconciliation tests

from decimal import Decimal

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.models import (
    Base,
    CollectionCentre,
    Cooperative,
    Farmer,
    JournalEntry,
    JournalEntryStatus,
    JournalLine,
    PaymentInstruction,
    PaymentState,
    ProduceDelivery,
    ReconciliationException,
)
from app.services.journal import (
    post_delivery_obligation,
    post_payment_reversal,
    post_payment_success,
)
from app.services.reconciliation import run_reconciliation


def make_delivery(
    session: Session,
    reference: str = "SETTLE-DELIVERY",
) -> ProduceDelivery:
    cooperative = Cooperative(
        external_reference=f"{reference}-COOP",
        name=f"{reference} Coop",
    )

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


def make_payment(
    delivery: ProduceDelivery,
    state: PaymentState = PaymentState.SUCCEEDED,
) -> PaymentInstruction:
    return PaymentInstruction(
        delivery=delivery,
        idempotency_key=f"payment-{delivery.delivery_reference}",
        amount=delivery.total_value,
        currency="KES",
        recipient_phone=delivery.farmer.phone_number,
        state=state,
    )


def test_journal_is_balanced_and_idempotent() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        delivery = make_delivery(session)

        first = post_delivery_obligation(session, delivery)
        second = post_delivery_obligation(session, delivery)

        session.commit()

        assert first.id == second.id

        assert sum(line.debit for line in first.lines) == sum(line.credit for line in first.lines)

        assert len(session.scalars(select(JournalEntry)).all()) == 1

    engine.dispose()


def test_reconciliation_classifies_unpaid_delivery() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        delivery = make_delivery(
            session,
            "UNPAID-DELIVERY",
        )

        run = run_reconciliation(session)
        session.commit()

        assert run.checked_deliveries == 1
        assert run.exception_count == 1

        exception = session.scalar(select(ReconciliationException))

        assert exception is not None
        assert exception.exception_type == "UNPAID_SETTLEMENT"
        assert exception.source_id == str(delivery.id)

    engine.dispose()


def test_confirmed_payment_can_post_settlement_journal() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        delivery = make_delivery(
            session,
            "PAID-DELIVERY",
        )

        payment = make_payment(delivery)

        session.add(payment)
        session.flush()

        entry = post_payment_success(session, payment)
        session.commit()

        assert entry.source_type == "payment"

        assert sum(line.debit for line in entry.lines) == sum(line.credit for line in entry.lines)

    engine.dispose()


def test_payment_journal_rejects_unbalanced_lines() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    from fastapi import HTTPException

    from app.services.journal import post_entry

    with Session(engine) as session:
        try:
            post_entry(
                session,
                entry_reference="INVALID-JOURNAL",
                source_type="test",
                source_id="test-001",
                description="Invalid journal test",
                lines=[
                    (
                        "ACCOUNT_A",
                        Decimal("100"),
                        Decimal("0"),
                        "Debit",
                    ),
                    (
                        "ACCOUNT_B",
                        Decimal("0"),
                        Decimal("90"),
                        "Credit",
                    ),
                ],
            )
        except HTTPException as exc:
            assert exc.status_code == 422
            assert exc.detail == "journal_not_balanced_or_invalid_lines"
        else:
            raise AssertionError("Unbalanced journal was accepted")

    engine.dispose()


def test_reconciliation_detects_wrong_payment_journal_amount() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        delivery = make_delivery(
            session,
            "WRONG-JOURNAL-DELIVERY",
        )

        payment = make_payment(delivery)

        session.add(payment)
        session.flush()

        invalid_entry = JournalEntry(
            entry_reference=f"PAYMENT-{payment.id}",
            source_type="payment",
            source_id=str(payment.id),
            description="Incorrect payment journal",
            status=JournalEntryStatus.POSTED,
            posted_at="2026-01-01T00:00:00+00:00",
            lines=[
                JournalLine(
                    account_code="FARMER_PAYABLE",
                    debit=Decimal("200"),
                    credit=Decimal("0"),
                ),
                JournalLine(
                    account_code="CASH",
                    debit=Decimal("0"),
                    credit=Decimal("200"),
                ),
            ],
        )

        session.add(invalid_entry)
        session.flush()

        run = run_reconciliation(session)
        session.commit()

        assert any(
            exception.exception_type == "INVALID_PAYMENT_JOURNAL" for exception in run.exceptions
        )

    engine.dispose()


def test_payment_reversal_creates_opposite_journal() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        delivery = make_delivery(
            session,
            "REVERSAL-DELIVERY",
        )

        payment = make_payment(delivery)

        session.add(payment)
        session.flush()

        original = post_payment_success(session, payment)

        payment.state = PaymentState.REVERSED

        reversal = post_payment_reversal(session, payment)

        session.commit()

        assert original.status == JournalEntryStatus.REVERSED
        assert reversal.status == JournalEntryStatus.POSTED
        assert reversal.reversal_of_id == original.id

        assert sum(line.debit for line in reversal.lines) == Decimal("250")
        assert sum(line.credit for line in reversal.lines) == Decimal("250")

        assert reversal.lines[0].account_code == "FARMER_PAYABLE"
        assert reversal.lines[0].credit == Decimal("250")

    engine.dispose()


def test_reconciliation_accepts_correctly_journaled_reversal() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        delivery = make_delivery(
            session,
            "RECONCILED-REVERSAL-DELIVERY",
        )

        payment = make_payment(delivery)

        session.add(payment)
        session.flush()

        post_payment_success(session, payment)

        payment.state = PaymentState.REVERSED

        post_payment_reversal(session, payment)

        run = run_reconciliation(session)
        session.commit()

        assert run.exception_count == 0

    engine.dispose()
