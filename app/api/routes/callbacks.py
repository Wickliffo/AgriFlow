# Batch 7 — callback inbox routes
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.callbacks import CallbackIngestionResponse, CallbackRequest
from app.services import callbacks

router = APIRouter(prefix="/v1/callbacks", tags=["callbacks"])


@router.post(
    "/{provider_name}/result",
    response_model=CallbackIngestionResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def result_callback(
    provider_name: str,
    payload: CallbackRequest,
    db: Session = Depends(get_db),
):
    return callbacks.commit_or_rollback(
        db, lambda: callbacks.ingest_callback(db, provider_name, "result", payload)
    )


@router.post(
    "/{provider_name}/timeout",
    response_model=CallbackIngestionResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def timeout_callback(
    provider_name: str,
    payload: CallbackRequest,
    db: Session = Depends(get_db),
):
    return callbacks.commit_or_rollback(
        db, lambda: callbacks.ingest_callback(db, provider_name, "timeout", payload)
    )
