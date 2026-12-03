# Batch 4 — agricultural workflow tests
from datetime import UTC, datetime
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
    PricingRule,
    ProduceItem,
)
from app.schemas.agriculture import DeliveryCreate, DeliveryLineCreate
from app.services.agriculture import create_delivery


def test_delivery_calculation_and_pricing_snapshot() -> None:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)

    def override_db():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as client:
            cooperative = client.post(
                "/v1/cooperatives",
                json={"external_reference": "COOP-001", "name": "North Cooperative"},
            ).json()
            farmer = client.post(
                "/v1/farmers",
                json={
                    "external_reference": "FARM-001",
                    "full_name": "Amina Otieno",
                    "phone_number": "+254700000001",
                    "cooperative_id": cooperative["id"],
                },
            ).json()
            centre = client.post(
                "/v1/collection-centres",
                json={
                    "cooperative_id": cooperative["id"],
                    "external_reference": "CENTRE-001",
                    "name": "North Collection Centre",
                },
            ).json()
            item = client.post(
                "/v1/produce-items",
                json={"code": "MAIZE", "name": "Maize", "unit": "kg"},
            ).json()
            rule = client.post(
                "/v1/pricing-rules",
                json={
                    "produce_item_id": item["id"],
                    "version": 1,
                    "unit_price": "12.50",
                    "deduction_rate": "0.04",
                    "effective_from": "2026-01-01T00:00:00Z",
                },
            ).json()
            response = client.post(
                "/v1/deliveries",
                json={
                    "farmer_id": farmer["id"],
                    "collection_centre_id": centre["id"],
                    "delivery_reference": "DEL-001",
                    "recorded_at": datetime.now(UTC).isoformat(),
                    "lines": [
                        {
                            "produce_item_id": item["id"],
                            "pricing_rule_id": rule["id"],
                            "quantity": "100",
                        }
                    ],
                },
            )

            assert response.status_code == 201, response.text
            delivery = response.json()
            assert Decimal(delivery["total_value"]) == Decimal("1200.0000")
            assert delivery["lines"][0]["pricing_rule_id"] == rule["id"]
            assert Decimal(delivery["lines"][0]["deduction_value"]) == Decimal("50.0000")
    finally:
        app.dependency_overrides.clear()


def test_delivery_rejects_farmer_from_another_cooperative() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        cooperative_one = Cooperative(
            external_reference="COOP-ONE",
            name="Cooperative One",
        )

        cooperative_two = Cooperative(
            external_reference="COOP-TWO",
            name="Cooperative Two",
        )

        farmer = Farmer(
            external_reference="FARMER-ONE",
            full_name="Farmer One",
            phone_number="+254700000050",
            cooperative=cooperative_one,
        )

        centre = CollectionCentre(
            external_reference="CENTRE-TWO",
            name="Centre Two",
            cooperative=cooperative_two,
        )

        item = ProduceItem(
            code="COOP-MAIZE",
            name="Cooperative Maize",
            unit="kg",
        )

        rule = PricingRule(
            produce_item=item,
            version=1,
            unit_price=Decimal("10"),
            deduction_rate=Decimal("0"),
            effective_from="2026-01-01T00:00:00+00:00",
        )

        session.add_all(
            [
                cooperative_one,
                cooperative_two,
                farmer,
                centre,
                item,
                rule,
            ]
        )

        session.flush()

        payload = DeliveryCreate(
            farmer_id=farmer.id,
            collection_centre_id=centre.id,
            delivery_reference="CROSS-COOP-DELIVERY",
            recorded_at=datetime(2026, 1, 2, tzinfo=UTC),
            lines=[
                DeliveryLineCreate(
                    produce_item_id=item.id,
                    pricing_rule_id=rule.id,
                    quantity=Decimal("10"),
                )
            ],
        )

        with pytest.raises(HTTPException) as exc_info:
            create_delivery(session, payload)

        assert exc_info.value.status_code == 422
        assert exc_info.value.detail == "farmer_collection_centre_cooperative_mismatch"

    engine.dispose()


def test_delivery_rejects_expired_pricing_rule() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        cooperative = Cooperative(
            external_reference="EXPIRED-COOP",
            name="Expired Rule Cooperative",
        )

        farmer = Farmer(
            external_reference="EXPIRED-FARM",
            full_name="Expired Rule Farmer",
            phone_number="+254700000051",
            cooperative=cooperative,
        )

        centre = CollectionCentre(
            external_reference="EXPIRED-CENTRE",
            name="Expired Rule Centre",
            cooperative=cooperative,
        )

        item = ProduceItem(
            code="EXPIRED-MAIZE",
            name="Expired Maize",
            unit="kg",
        )

        rule = PricingRule(
            produce_item=item,
            version=1,
            unit_price=Decimal("10"),
            deduction_rate=Decimal("0"),
            effective_from="2026-01-01T00:00:00+00:00",
            effective_to="2026-01-31T23:59:59+00:00",
        )

        session.add_all(
            [
                cooperative,
                farmer,
                centre,
                item,
                rule,
            ]
        )

        session.flush()

        payload = DeliveryCreate(
            farmer_id=farmer.id,
            collection_centre_id=centre.id,
            delivery_reference="EXPIRED-PRICE-DELIVERY",
            recorded_at=datetime(2026, 2, 1, tzinfo=UTC),
            lines=[
                DeliveryLineCreate(
                    produce_item_id=item.id,
                    pricing_rule_id=rule.id,
                    quantity=Decimal("10"),
                )
            ],
        )

        with pytest.raises(HTTPException) as exc_info:
            create_delivery(session, payload)

        assert exc_info.value.status_code == 422
        assert exc_info.value.detail == "pricing_rule_expired"

    engine.dispose()
