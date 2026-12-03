# Batch 4 — delivery, pricing, and deductions with business-rule validation

from datetime import UTC, datetime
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
    return value.quantize(
        MONEY_QUANTUM,
        rounding=ROUND_HALF_UP,
    )


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)

    return value.astimezone(UTC)


def create_cooperative(
    db: Session,
    payload: CooperativeCreate,
) -> Cooperative:
    cooperative = Cooperative(**payload.model_dump())

    db.add(cooperative)
    db.flush()

    return cooperative


def create_farmer(
    db: Session,
    payload: FarmerCreate,
) -> Farmer:
    if payload.cooperative_id:
        cooperative = db.get(Cooperative, payload.cooperative_id)

        if cooperative is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="cooperative_not_found",
            )

        if not cooperative.active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="cooperative_inactive",
            )

    farmer = Farmer(**payload.model_dump())

    db.add(farmer)
    db.flush()

    return farmer


def create_collection_centre(
    db: Session,
    payload: CollectionCentreCreate,
) -> CollectionCentre:
    cooperative = db.get(Cooperative, payload.cooperative_id)

    if cooperative is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="cooperative_not_found",
        )

    if not cooperative.active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="cooperative_inactive",
        )

    centre = CollectionCentre(**payload.model_dump())

    db.add(centre)
    db.flush()

    return centre


def create_produce_item(
    db: Session,
    payload: ProduceItemCreate,
) -> ProduceItem:
    item = ProduceItem(**payload.model_dump())

    db.add(item)
    db.flush()

    return item


def create_pricing_rule(
    db: Session,
    payload: PricingRuleCreate,
) -> PricingRule:
    item = db.get(ProduceItem, payload.produce_item_id)

    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="produce_item_not_found",
        )

    if not item.active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="produce_item_inactive",
        )

    effective_from = _utc(payload.effective_from)
    effective_to = _utc(payload.effective_to) if payload.effective_to else None

    if effective_to is not None and effective_to <= effective_from:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="pricing_rule_effective_to_must_be_after_effective_from",
        )

    existing = db.scalar(
        select(PricingRule).where(
            PricingRule.produce_item_id == payload.produce_item_id,
            PricingRule.version == payload.version,
        )
    )

    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="pricing_version_exists",
        )

    values = payload.model_dump()
    values["effective_from"] = effective_from.isoformat()
    values["effective_to"] = effective_to.isoformat() if effective_to else None

    rule = PricingRule(**values)

    db.add(rule)
    db.flush()

    return rule


def create_delivery(
    db: Session,
    payload: DeliveryCreate,
) -> ProduceDelivery:
    farmer = db.get(Farmer, payload.farmer_id)

    if farmer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="farmer_not_found",
        )

    if not farmer.active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="farmer_inactive",
        )

    centre = db.get(CollectionCentre, payload.collection_centre_id)

    if centre is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="collection_centre_not_found",
        )

    if not centre.active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="collection_centre_inactive",
        )

    # A farmer assigned to a cooperative cannot deliver through another
    # cooperative's collection centre. Unassigned farmers remain supported
    # because cooperative_id is nullable in the existing model.
    if farmer.cooperative_id is not None and farmer.cooperative_id != centre.cooperative_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="farmer_collection_centre_cooperative_mismatch",
        )

    if db.scalar(
        select(ProduceDelivery).where(
            ProduceDelivery.delivery_reference == payload.delivery_reference
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="delivery_reference_exists",
        )

    recorded_at = _utc(payload.recorded_at)

    delivery = ProduceDelivery(
        farmer_id=farmer.id,
        collection_centre_id=centre.id,
        delivery_reference=payload.delivery_reference,
        recorded_at=recorded_at.isoformat(),
        total_value=Decimal("0"),
    )

    total = Decimal("0")

    for line_payload in payload.lines:
        item = db.get(
            ProduceItem,
            line_payload.produce_item_id,
        )

        if item is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="produce_item_not_found",
            )

        if not item.active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="produce_item_inactive",
            )

        rule = db.get(
            PricingRule,
            line_payload.pricing_rule_id,
        )

        if rule is None or rule.produce_item_id != item.id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="pricing_rule_mismatch",
            )

        if not rule.active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="pricing_rule_inactive",
            )

        effective_from = _utc(datetime.fromisoformat(rule.effective_from))

        effective_to = (
            _utc(datetime.fromisoformat(rule.effective_to)) if rule.effective_to else None
        )

        if recorded_at < effective_from:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="pricing_rule_not_yet_effective",
            )

        if effective_to is not None and recorded_at > effective_to:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="pricing_rule_expired",
            )

        quantity = Decimal(line_payload.quantity)
        unit_price = Decimal(rule.unit_price)
        deduction_rate = Decimal(rule.deduction_rate)

        gross = money(quantity * unit_price)
        deduction = money(gross * deduction_rate)
        net = money(gross - deduction)

        delivery.lines.append(
            DeliveryLine(
                produce_item_id=item.id,
                pricing_rule_id=rule.id,
                quantity=quantity,
                unit_price=unit_price,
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
