# Batch 6 — provider service state-transition tests

from decimal import Decimal

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.integrations.providers import SimulationScenario
from app.models import (
    Base,
    CollectionCentre,
    Cooperative,
    Farmer,
    PaymentInstruction,
    PaymentState,
    ProduceDelivery,
)
from app.schemas.provider import PaymentSubmissionRequest
from app.services.provider import submit_payment


def make_pending_payment(session: Session) -> PaymentInstruction:
    cooperative = Cooperative(
        external_reference="PROVIDER-COOP",
        name="Provider Cooperative",
    )

    farmer = Farmer(
        external_reference="PROVIDER-FARM",
        full_name="Provider Farmer",
        phone_number="+254700000030",
        cooperative=cooperative,
    )

    centre = CollectionCentre(
        external_reference="PROVIDER-CENTRE",
        name="Provider Centre",
        cooperative=cooperative,
    )

    delivery = ProduceDelivery(
        farmer=farmer,
        collection_centre=centre,
        delivery_reference="PROVIDER-DELIVERY",
        recorded_at="2026-01-01T00:00:00+00:00",
        total_value=Decimal("300"),
    )

    payment = PaymentInstruction(
        delivery=delivery,
        idempotency_key="provider-payment-key",
        amount=Decimal("300"),
        currency="KES",
        recipient_phone=farmer.phone_number,
        state=PaymentState.PENDING,
    )

    session.add(payment)
    session.flush()

    return payment


def test_unknown_provider_result_records_submission_and_unknown_state() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        payment = make_pending_payment(session)

        result = submit_payment(
            session,
            payment,
            PaymentSubmissionRequest(
                scenario=SimulationScenario.UNKNOWN.value,
            ),
        )

        session.commit()

        assert result["outcome"] == "UNKNOWN"
        assert result["accepted"] is False
        assert payment.state == PaymentState.UNKNOWN

        assert len(payment.attempts) == 1
        assert payment.attempts[0].state == PaymentState.UNKNOWN

        assert [transition.to_state for transition in payment.transitions] == [
            PaymentState.SUBMITTED,
            PaymentState.UNKNOWN,
        ]

    engine.dispose()


def test_successful_provider_submission_reaches_acknowledged_state() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        payment = make_pending_payment(session)

        result = submit_payment(
            session,
            payment,
            PaymentSubmissionRequest(
                scenario=SimulationScenario.SUCCESS.value,
            ),
        )

        session.commit()

        assert result["outcome"] == "ACKNOWLEDGED"
        assert result["accepted"] is True
        assert payment.state == PaymentState.ACKNOWLEDGED

        assert len(payment.attempts) == 1
        assert payment.attempts[0].state == PaymentState.ACKNOWLEDGED
        assert payment.provider_reference is not None

    engine.dispose()
