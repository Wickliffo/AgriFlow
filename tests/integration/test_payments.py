# Batch 5 — payment lifecycle tests
from decimal import Decimal

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.session import get_db
from app.main import app
from app.models import (
    Base,
    CollectionCentre,
    Cooperative,
    Farmer,
    PaymentState,
    PricingRule,
    ProduceDelivery,
    ProduceItem,
)
from app.schemas.payments import PaymentInstructionCreate
from app.services.payments import create_payment_instruction


def test_payment_idempotency_and_state_machine() -> None:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)

    with session_factory() as session:
        cooperative = Cooperative(external_reference="COOP-PAY", name="Payment Coop")
        farmer = Farmer(
            external_reference="FARM-PAY",
            full_name="Payment Farmer",
            phone_number="+254700000099",
            cooperative=cooperative,
        )
        centre = CollectionCentre(
            external_reference="CENTRE-PAY", name="Payment Centre", cooperative=cooperative
        )
        item = ProduceItem(code="PAY-MAIZE", name="Payment Maize", unit="kg")
        rule = PricingRule(
            produce_item=item,
            version=1,
            unit_price=Decimal("10"),
            deduction_rate=Decimal("0"),
            effective_from="2026-01-01T00:00:00+00:00",
        )
        delivery = ProduceDelivery(
            farmer=farmer,
            collection_centre=centre,
            delivery_reference="DEL-PAY",
            recorded_at="2026-01-01T00:00:00+00:00",
            total_value=Decimal("1000"),
        )
        session.add_all([cooperative, farmer, centre, item, rule, delivery])
        session.commit()
        delivery_id = delivery.id

    def override_db():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as client:
            payload = {
                "delivery_id": str(delivery_id),
                "idempotency_key": "payment-key-001",
                "recipient_phone": "+254700000099",
                "currency": "KES",
            }
            first = client.post("/v1/payments", json=payload)
            second = client.post("/v1/payments", json=payload)
            assert first.status_code == 201
            assert second.status_code == 201
            assert first.json()["id"] == second.json()["id"]
            payment_id = first.json()["id"]

            submitted = client.post(
                f"/v1/payments/{payment_id}/transitions",
                json={"to_state": "SUBMITTED", "reason": "queued_for_provider"},
            )
            assert submitted.status_code == 200
            assert submitted.json()["state"] == PaymentState.SUBMITTED
            assert len(submitted.json()["attempts"]) == 1

            invalid = client.post(
                f"/v1/payments/{payment_id}/transitions",
                json={"to_state": "SUCCEEDED", "reason": "skip_ack"},
            )
            assert invalid.status_code == 409
    finally:
        app.dependency_overrides.clear()


def test_idempotency_key_cannot_be_reused_for_another_delivery() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        cooperative = Cooperative(
            external_reference="IDEMPOTENCY-COOP",
            name="Idempotency Cooperative",
        )

        farmer = Farmer(
            external_reference="IDEMPOTENCY-FARM",
            full_name="Idempotency Farmer",
            phone_number="+254700000040",
            cooperative=cooperative,
        )

        centre = CollectionCentre(
            external_reference="IDEMPOTENCY-CENTRE",
            name="Idempotency Centre",
            cooperative=cooperative,
        )

        delivery_one = ProduceDelivery(
            farmer=farmer,
            collection_centre=centre,
            delivery_reference="IDEMPOTENCY-DELIVERY-001",
            recorded_at="2026-01-01T00:00:00+00:00",
            total_value=Decimal("100"),
        )

        delivery_two = ProduceDelivery(
            farmer=farmer,
            collection_centre=centre,
            delivery_reference="IDEMPOTENCY-DELIVERY-002",
            recorded_at="2026-01-02T00:00:00+00:00",
            total_value=Decimal("200"),
        )

        session.add_all([delivery_one, delivery_two])
        session.flush()

        first = create_payment_instruction(
            session,
            PaymentInstructionCreate(
                delivery_id=delivery_one.id,
                idempotency_key="same-idempotency-key",
                recipient_phone=farmer.phone_number,
                currency="KES",
            ),
        )

        session.commit()

        assert first.delivery_id == delivery_one.id

        with pytest.raises(HTTPException) as exc_info:
            create_payment_instruction(
                session,
                PaymentInstructionCreate(
                    delivery_id=delivery_two.id,
                    idempotency_key="same-idempotency-key",
                    recipient_phone=farmer.phone_number,
                    currency="KES",
                ),
            )

        assert exc_info.value.status_code == 409
        assert exc_info.value.detail == "idempotency_key_reused_with_different_request"

    engine.dispose()


def test_delivery_cannot_receive_a_second_payment_instruction() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        cooperative = Cooperative(
            external_reference="SECOND-PAYMENT-COOP",
            name="Second Payment Cooperative",
        )

        farmer = Farmer(
            external_reference="SECOND-PAYMENT-FARM",
            full_name="Second Payment Farmer",
            phone_number="+254700000041",
            cooperative=cooperative,
        )

        centre = CollectionCentre(
            external_reference="SECOND-PAYMENT-CENTRE",
            name="Second Payment Centre",
            cooperative=cooperative,
        )

        delivery = ProduceDelivery(
            farmer=farmer,
            collection_centre=centre,
            delivery_reference="SECOND-PAYMENT-DELIVERY",
            recorded_at="2026-01-01T00:00:00+00:00",
            total_value=Decimal("100"),
        )

        session.add(delivery)
        session.flush()

        create_payment_instruction(
            session,
            PaymentInstructionCreate(
                delivery_id=delivery.id,
                idempotency_key="first-payment-key",
                recipient_phone=farmer.phone_number,
                currency="KES",
            ),
        )

        session.commit()

        with pytest.raises(HTTPException) as exc_info:
            create_payment_instruction(
                session,
                PaymentInstructionCreate(
                    delivery_id=delivery.id,
                    idempotency_key="second-payment-key",
                    recipient_phone=farmer.phone_number,
                    currency="KES",
                ),
            )

        assert exc_info.value.status_code == 409
        assert exc_info.value.detail == "payment_instruction_already_exists_for_delivery"

    engine.dispose()
