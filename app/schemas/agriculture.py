# Batch 4 — agricultural workflow schemas
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CooperativeCreate(BaseModel):
    external_reference: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=160)


class CooperativeRead(ORMModel):
    id: UUID
    external_reference: str
    name: str
    active: bool


class FarmerCreate(BaseModel):
    external_reference: str = Field(min_length=1, max_length=80)
    full_name: str = Field(min_length=1, max_length=160)
    phone_number: str = Field(min_length=3, max_length=32)
    cooperative_id: UUID | None = None


class FarmerRead(ORMModel):
    id: UUID
    external_reference: str
    full_name: str
    phone_number: str
    cooperative_id: UUID | None
    active: bool


class CollectionCentreCreate(BaseModel):
    cooperative_id: UUID
    external_reference: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=160)
    location: str | None = Field(default=None, max_length=255)


class CollectionCentreRead(ORMModel):
    id: UUID
    cooperative_id: UUID
    external_reference: str
    name: str
    location: str | None
    active: bool


class ProduceItemCreate(BaseModel):
    code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=120)
    unit: str = Field(min_length=1, max_length=20)


class ProduceItemRead(ORMModel):
    id: UUID
    code: str
    name: str
    unit: str
    active: bool


class PricingRuleCreate(BaseModel):
    produce_item_id: UUID
    version: int = Field(ge=1)
    unit_price: Decimal = Field(ge=0, decimal_places=4)
    deduction_rate: Decimal = Field(default=Decimal("0"), ge=0, le=1, decimal_places=6)
    effective_from: datetime
    effective_to: datetime | None = None


class PricingRuleRead(ORMModel):
    id: UUID
    produce_item_id: UUID
    version: int
    unit_price: Decimal
    deduction_rate: Decimal
    effective_from: str
    effective_to: str | None
    active: bool


class DeliveryLineCreate(BaseModel):
    produce_item_id: UUID
    pricing_rule_id: UUID
    quantity: Decimal = Field(gt=0, decimal_places=4)


class DeliveryCreate(BaseModel):
    farmer_id: UUID
    collection_centre_id: UUID
    delivery_reference: str = Field(min_length=1, max_length=80)
    recorded_at: datetime
    lines: list[DeliveryLineCreate] = Field(min_length=1)


class DeliveryLineRead(ORMModel):
    id: UUID
    produce_item_id: UUID
    pricing_rule_id: UUID
    quantity: Decimal
    unit_price: Decimal
    gross_value: Decimal
    deduction_value: Decimal
    net_value: Decimal


class DeliveryRead(ORMModel):
    id: UUID
    farmer_id: UUID
    collection_centre_id: UUID
    delivery_reference: str
    recorded_at: str
    total_value: Decimal
    status: str
    lines: list[DeliveryLineRead]
