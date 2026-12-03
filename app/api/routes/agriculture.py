# Batch 4 — agricultural API routes
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.agriculture import (
    CollectionCentreCreate,
    CollectionCentreRead,
    CooperativeCreate,
    CooperativeRead,
    DeliveryCreate,
    DeliveryRead,
    FarmerCreate,
    FarmerRead,
    PricingRuleCreate,
    PricingRuleRead,
    ProduceItemCreate,
    ProduceItemRead,
)
from app.services import agriculture

router = APIRouter(prefix="/v1", tags=["agriculture"])


@router.post("/cooperatives", response_model=CooperativeRead, status_code=status.HTTP_201_CREATED)
def register_cooperative(payload: CooperativeCreate, db: Session = Depends(get_db)):
    return agriculture.commit_or_rollback(db, lambda: agriculture.create_cooperative(db, payload))


@router.post("/farmers", response_model=FarmerRead, status_code=status.HTTP_201_CREATED)
def register_farmer(payload: FarmerCreate, db: Session = Depends(get_db)):
    return agriculture.commit_or_rollback(db, lambda: agriculture.create_farmer(db, payload))


@router.post(
    "/collection-centres",
    response_model=CollectionCentreRead,
    status_code=status.HTTP_201_CREATED,
)
def register_collection_centre(payload: CollectionCentreCreate, db: Session = Depends(get_db)):
    return agriculture.commit_or_rollback(
        db, lambda: agriculture.create_collection_centre(db, payload)
    )


@router.post("/produce-items", response_model=ProduceItemRead, status_code=status.HTTP_201_CREATED)
def register_produce_item(payload: ProduceItemCreate, db: Session = Depends(get_db)):
    return agriculture.commit_or_rollback(db, lambda: agriculture.create_produce_item(db, payload))


@router.post("/pricing-rules", response_model=PricingRuleRead, status_code=status.HTTP_201_CREATED)
def register_pricing_rule(payload: PricingRuleCreate, db: Session = Depends(get_db)):
    return agriculture.commit_or_rollback(db, lambda: agriculture.create_pricing_rule(db, payload))


@router.post("/deliveries", response_model=DeliveryRead, status_code=status.HTTP_201_CREATED)
def record_delivery(payload: DeliveryCreate, db: Session = Depends(get_db)):
    return agriculture.commit_or_rollback(db, lambda: agriculture.create_delivery(db, payload))
