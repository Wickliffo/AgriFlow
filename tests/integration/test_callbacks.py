# Batch 7 — callback ingestion, deduplication and late-result tests

from decimal import Decimal

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.models import (
    Base,
    CallbackInbox,
    CollectionCentre,
    Cooperative,
    Farmer,
    OutboxEvent,
    PaymentInstruction,
    PaymentState,
    PaymentTransition,
    ProduceDelivery,
)
from app.schemas.callbacks import CallbackRequest
from app.services.callbacks import ingest_callback


def make_payment(
    session: Session,
    reference: str,
    state: PaymentState = PaymentState.ACKNOWLEDGED,
) -> PaymentInstruction:
    cooperative = Cooperative(
        external_reference=f"{reference}-COOP",
        name=f"{reference} Cooperative",
    )

    farmer = Farmer(
        external_reference=f"{reference}-FARM",
        full_name="Callback Farmer",
        phone_number="+254700000010",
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
        delivery_reference=f"{reference}-DELIVERY",
        recorded_at="2026-01-01T00:00:00+00:00",
        total_value=Decimal("100"),
    )

    payment = PaymentInstruction(
        delivery=delivery,
        idempotency_key=f"{reference}-payment-key",
        amount=Decimal("100"),
        currency="KES",
        recipient_phone=farmer.phone_number,
        state=state,
        provider_reference=f"SIM-{reference}",
    )

    session.add(payment)
    session.flush()

    return payment


def test_callback_is_idempotent_and_creates_one_outbox_event() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        payment = make_payment(
            session,
            "CALLBACK-001",
        )

        request = CallbackRequest(
            event_id="callback-event-001",
            payment_id=payment.id,
            provider_reference=payment.provider_reference,
            result="SUCCEEDED",
            payload={"raw": "provider-payload"},
        )

        first = ingest_callback(
            session,
            "simulated",
            "result",
            request,
        )

        second = ingest_callback(
            session,
            "simulated",
            "result",
            request,
        )

        session.commit()

        assert first["detail"] == "callback_processed"
        assert first["payment_state"] == PaymentState.SUCCEEDED
        assert second["duplicate"] is True

        assert session.scalar(
            select(CallbackInbox).where(CallbackInbox.event_id == request.event_id)
        )

        assert len(session.scalars(select(OutboxEvent)).all()) == 1

    engine.dispose()


def test_unmatched_callback_is_recorded_without_financial_effect() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        result = ingest_callback(
            session,
            "simulated",
            "result",
            CallbackRequest(
                event_id="callback-unmatched-001",
                result="SUCCEEDED",
            ),
        )

        session.commit()

        assert result["matched"] is False
        assert result["detail"] == "callback_recorded_unmatched"

        assert session.scalar(select(OutboxEvent)) is None

    engine.dispose()


def test_late_success_callback_resolves_unknown_payment_through_review() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        payment = make_payment(
            session,
            "CALLBACK-LATE",
            PaymentState.UNKNOWN,
        )

        request = CallbackRequest(
            event_id="callback-late-success-001",
            payment_id=payment.id,
            provider_reference=payment.provider_reference,
            result="SUCCEEDED",
            reason="late_provider_confirmation",
        )

        result = ingest_callback(
            session,
            "simulated",
            "result",
            request,
        )

        session.commit()

        assert result["detail"] == "callback_processed"
        assert payment.state == PaymentState.SUCCEEDED

        transitions = session.scalars(
            select(PaymentTransition)
            .where(PaymentTransition.payment_instruction_id == payment.id)
            .order_by(PaymentTransition.sequence_number)
        ).all()

        assert [transition.to_state for transition in transitions] == [
            PaymentState.UNDER_REVIEW,
            PaymentState.SUCCEEDED,
        ]

        assert len(session.scalars(select(OutboxEvent)).all()) == 1

    engine.dispose()


def test_repeated_final_result_with_new_event_id_does_not_duplicate_outbox() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        payment = make_payment(
            session,
            "CALLBACK-REPEAT",
        )

        first = ingest_callback(
            session,
            "simulated",
            "result",
            CallbackRequest(
                event_id="callback-repeat-001",
                payment_id=payment.id,
                result="SUCCEEDED",
            ),
        )

        second = ingest_callback(
            session,
            "simulated",
            "result",
            CallbackRequest(
                event_id="callback-repeat-002",
                payment_id=payment.id,
                result="SUCCEEDED",
            ),
        )

        session.commit()

        assert first["detail"] == "callback_processed"
        assert second["detail"] == "callback_already_reflected_in_payment_state"

        assert len(session.scalars(select(OutboxEvent)).all()) == 1

    engine.dispose()
