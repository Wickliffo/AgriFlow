# Batch 4 — agricultural workflow tests
from datetime import UTC, datetime
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.session import get_db
from app.main import app
from app.models import Base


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
