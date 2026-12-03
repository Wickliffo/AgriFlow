# Batch 7 — callback and outbox tests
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
    ProduceDelivery,
)
from app.schemas.callbacks import CallbackRequest
from app.services.callbacks import ingest_callback


def test_callback_is_idempotent_and_creates_one_outbox_event() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        cooperative = Cooperative(external_reference="CALLBACK-COOP", name="Callback Coop")
        farmer = Farmer(
            external_reference="CALLBACK-FARM",
            full_name="Callback Farmer",
            phone_number="+254700000010",
            cooperative=cooperative,
        )
        centre = CollectionCentre(
            external_reference="CALLBACK-CENTRE",
            name="Callback Centre",
            cooperative=cooperative,
        )
        delivery = ProduceDelivery(
            farmer=farmer,
            collection_centre=centre,
            delivery_reference="CALLBACK-DELIVERY",
            recorded_at="2026-01-01T00:00:00+00:00",
            total_value=Decimal("100"),
        )
        payment = PaymentInstruction(
            delivery=delivery,
            idempotency_key="callback-payment-key",
            amount=Decimal("100"),
            currency="KES",
            recipient_phone=farmer.phone_number,
            state=PaymentState.ACKNOWLEDGED,
            provider_reference="SIM-CALLBACK-001",
        )
        session.add(payment)
        session.commit()
        payment_id = payment.id

        request = CallbackRequest(
            event_id="callback-event-001",
            payment_id=payment_id,
            provider_reference="SIM-CALLBACK-001",
            result="SUCCEEDED",
            payload={"raw": "provider-payload"},
        )
        first = ingest_callback(session, "simulated", "result", request)
        second = ingest_callback(session, "simulated", "result", request)
        session.commit()

        assert first["detail"] == "callback_processed"
        assert first["payment_state"] == PaymentState.SUCCEEDED
        assert second["duplicate"] is True
        assert session.scalar(
            select(CallbackInbox).where(CallbackInbox.event_id == request.event_id)
        )
        assert len(session.scalars(select(OutboxEvent)).all()) == 1


def test_unmatched_callback_is_recorded_without_financial_effect() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        result = ingest_callback(
            session,
            "simulated",
            "result",
            CallbackRequest(event_id="callback-unmatched-001", result="SUCCEEDED"),
        )
        session.commit()

        assert result["matched"] is False
        assert result["detail"] == "callback_recorded_unmatched"
        assert session.scalar(select(OutboxEvent)) is None
