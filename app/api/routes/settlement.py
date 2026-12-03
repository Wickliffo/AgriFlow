# Batch 9 — settlement and reconciliation routes
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import PaymentInstruction, ProduceDelivery
from app.schemas.settlement import JournalEntryRead, ReconciliationRunRead
from app.services import journal, reconciliation

router = APIRouter(prefix="/v1/settlement", tags=["settlement"])


@router.post("/deliveries/{delivery_id}/journal", response_model=JournalEntryRead)
def journal_delivery(delivery_id: UUID, db: Session = Depends(get_db)):
    delivery = db.get(ProduceDelivery, delivery_id)
    if delivery is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="delivery_not_found")
    return journal.commit_or_rollback(db, lambda: journal.post_delivery_obligation(db, delivery))


@router.post("/payments/{payment_id}/journal", response_model=JournalEntryRead)
def journal_payment(payment_id: UUID, db: Session = Depends(get_db)):
    payment = db.get(PaymentInstruction, payment_id)
    if payment is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="payment_not_found")
    return journal.commit_or_rollback(db, lambda: journal.post_payment_success(db, payment))


@router.post("/reconciliation", response_model=ReconciliationRunRead)
def reconcile(db: Session = Depends(get_db)):
    return reconciliation.commit_or_rollback(db, lambda: reconciliation.run_reconciliation(db))
