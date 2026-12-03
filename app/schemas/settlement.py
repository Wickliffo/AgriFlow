# Batch 9 — settlement and reconciliation schemas
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models import JournalEntryStatus, ReconciliationExceptionStatus


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class JournalLineRead(ORMModel):
    account_code: str
    debit: Decimal
    credit: Decimal
    memo: str | None


class JournalEntryRead(ORMModel):
    id: UUID
    entry_reference: str
    source_type: str
    source_id: str
    description: str
    status: JournalEntryStatus
    lines: list[JournalLineRead]


class ReconciliationExceptionRead(ORMModel):
    id: UUID
    exception_type: str
    status: ReconciliationExceptionStatus
    source_type: str
    source_id: str
    evidence: dict[str, object]
    explanation: str


class ReconciliationRunRead(ORMModel):
    id: UUID
    status: str
    checked_deliveries: int
    checked_payments: int
    exception_count: int
    exceptions: list[ReconciliationExceptionRead]
