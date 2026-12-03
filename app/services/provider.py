# Batch 6 — provider adapter and outcome simulation

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.integrations.providers import (
    SimulatedPaymentProvider,
    SimulationScenario,
)
from app.models import PaymentInstruction, PaymentState
from app.schemas.payments import PaymentTransitionRequest
from app.schemas.provider import PaymentSubmissionRequest
from app.services import payments

provider = SimulatedPaymentProvider()


def submit_payment(
    db: Session,
    payment: PaymentInstruction,
    request: PaymentSubmissionRequest,
) -> dict[str, object]:
    if payment.state != PaymentState.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"payment_not_submittable:{payment.state}",
        )

    try:
        scenario = SimulationScenario(request.scenario)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="unsupported_simulation_scenario",
        ) from exc

    submission = provider.submit(
        payment_id=str(payment.id),
        amount=str(payment.amount),
        currency=payment.currency,
        recipient_phone=payment.recipient_phone,
        scenario=scenario,
    )

    # Record that a submission was attempted before interpreting its outcome.
    # A timeout or uncertain response does not mean that the provider did nothing.
    payments.transition_payment(
        db,
        payment,
        PaymentTransitionRequest(
            to_state=PaymentState.SUBMITTED,
            reason="provider_submission_attempted",
            actor="provider-adapter",
        ),
    )

    if submission.outcome == "UNKNOWN":
        # Do not retry automatically. The provider may have processed the payout.
        payments.transition_payment(
            db,
            payment,
            PaymentTransitionRequest(
                to_state=PaymentState.UNKNOWN,
                reason="provider_submission_timeout_or_unknown",
                actor="provider-adapter",
            ),
        )
    else:
        payments.transition_payment(
            db,
            payment,
            PaymentTransitionRequest(
                to_state=PaymentState.ACKNOWLEDGED,
                reason="provider_acknowledgement_received",
                actor="provider-adapter",
                provider_reference=submission.provider_reference,
            ),
        )

    return {
        "payment": payment,
        "provider": provider.name,
        "accepted": submission.accepted,
        "outcome": submission.outcome,
        "provider_reference": submission.provider_reference,
        "callback_payload": submission.callback_payload,
    }


def get_payment(db: Session, payment_id: UUID) -> PaymentInstruction:
    return payments.get_payment(db, payment_id)


def commit_or_rollback(db: Session, operation):
    try:
        result = operation()
        db.commit()

        if isinstance(result, dict) and "payment" in result:
            db.refresh(result["payment"])
        else:
            db.refresh(result)

        return result

    except Exception:
        db.rollback()
        raise
