# Batch 4 — delivery, pricing, and deductions
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    CollectionCentre,
    Cooperative,
    DeliveryLine,
    Farmer,
    PricingRule,
    ProduceDelivery,
    ProduceItem,
)
from app.schemas.agriculture import (
    CollectionCentreCreate,
    CooperativeCreate,
    DeliveryCreate,
    FarmerCreate,
    PricingRuleCreate,
    ProduceItemCreate,
)

MONEY_QUANTUM = Decimal("0.0001")


def money(value: Decimal) -> Decimal:
    return value.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)


def create_cooperative(db: Session, payload: CooperativeCreate) -> Cooperative:
    cooperative = Cooperative(**payload.model_dump())
    db.add(cooperative)
    db.flush()
    return cooperative


def create_farmer(db: Session, payload: FarmerCreate) -> Farmer:
    if payload.cooperative_id and db.get(Cooperative, payload.cooperative_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="cooperative_not_found")
    farmer = Farmer(**payload.model_dump())
    db.add(farmer)
    db.flush()
    return farmer


def create_collection_centre(db: Session, payload: CollectionCentreCreate) -> CollectionCentre:
    if db.get(Cooperative, payload.cooperative_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="cooperative_not_found")
    centre = CollectionCentre(**payload.model_dump())
    db.add(centre)
    db.flush()
    return centre


def create_produce_item(db: Session, payload: ProduceItemCreate) -> ProduceItem:
    item = ProduceItem(**payload.model_dump())
    db.add(item)
    db.flush()
    return item


def create_pricing_rule(db: Session, payload: PricingRuleCreate) -> PricingRule:
    if db.get(ProduceItem, payload.produce_item_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="produce_item_not_found")
    existing = db.scalar(
        select(PricingRule).where(
            PricingRule.produce_item_id == payload.produce_item_id,
            PricingRule.version == payload.version,
        )
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="pricing_version_exists")
    values = payload.model_dump()
    values["effective_from"] = payload.effective_from.isoformat()
    values["effective_to"] = payload.effective_to.isoformat() if payload.effective_to else None
    rule = PricingRule(**values)
    db.add(rule)
    db.flush()
    return rule


def create_delivery(db: Session, payload: DeliveryCreate) -> ProduceDelivery:
    if db.get(Farmer, payload.farmer_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="farmer_not_found")
    if db.get(CollectionCentre, payload.collection_centre_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="collection_centre_not_found"
        )
    if db.scalar(
        select(ProduceDelivery).where(
            ProduceDelivery.delivery_reference == payload.delivery_reference
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="delivery_reference_exists"
        )

    delivery = ProduceDelivery(
        farmer_id=payload.farmer_id,
        collection_centre_id=payload.collection_centre_id,
        delivery_reference=payload.delivery_reference,
        recorded_at=payload.recorded_at.isoformat(),
        total_value=Decimal("0"),
    )
    total = Decimal("0")
    for line_payload in payload.lines:
        item = db.get(ProduceItem, line_payload.produce_item_id)
        rule = db.get(PricingRule, line_payload.pricing_rule_id)
        if item is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="produce_item_not_found"
            )
        if rule is None or rule.produce_item_id != item.id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="pricing_rule_mismatch"
            )
        quantity = line_payload.quantity
        gross = money(quantity * rule.unit_price)
        deduction = money(gross * rule.deduction_rate)
        net = money(gross - deduction)
        delivery.lines.append(
            DeliveryLine(
                produce_item_id=item.id,
                pricing_rule_id=rule.id,
                quantity=quantity,
                unit_price=rule.unit_price,
                gross_value=gross,
                deduction_value=deduction,
                net_value=net,
            )
        )
        total += net
    delivery.total_value = money(total)
    db.add(delivery)
    db.flush()
    return delivery


def commit_or_rollback(db: Session, operation):
    try:
        result = operation()
        db.commit()
        db.refresh(result)
        return result
    except Exception:
        db.rollback()
        raise
