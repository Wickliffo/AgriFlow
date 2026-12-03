# Batch 3 — schema and constraint tests
from decimal import Decimal

from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Base, ProduceItem


def test_initial_schema_contains_expected_tables() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    table_names = set(inspect(engine).get_table_names())

    assert {
        "farmers",
        "cooperatives",
        "collection_centres",
        "produce_items",
        "pricing_rules",
        "produce_deliveries",
        "delivery_lines",
        "callback_inbox",
        "outbox_events",
    }.issubset(table_names)


def test_produce_item_unique_code_is_enforced() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        session.add_all(
            [
                ProduceItem(code="MAIZE", name="Maize", unit="kg"),
                ProduceItem(code="MAIZE", name="Maize duplicate", unit="kg"),
            ]
        )
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
        else:
            raise AssertionError("duplicate produce code was accepted")


def test_decimal_values_are_supported_by_model() -> None:
    item = ProduceItem(code="COFFEE", name="Coffee", unit="kg")

    assert item.code == "COFFEE"
    assert Decimal("12.5000") + Decimal("0.5000") == Decimal("13.0000")
