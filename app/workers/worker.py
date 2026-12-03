# Batch 8 — asynchronous worker and idempotent event processing

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    EventProcessingHistory,
    EventProcessingStatus,
    PaymentInstruction,
    PaymentState,
)
from app.services import journal
from app.workers.local_queue import LocalQueue, QueueMessage


class LocalWorker:
    def __init__(
        self,
        db: Session,
        queue,
        max_attempts: int = 5,
    ) -> None:
        self.db = db
        self.queue = queue
        self.max_attempts = max_attempts

    def process_one(self) -> bool:
        message = self.queue.receive()

        if message is None:
            return False

        history = self.db.scalar(
            select(EventProcessingHistory).where(
                EventProcessingHistory.event_id == message.event_id
            )
        )

        # A previously completed event must never post its journal again.
        if history is not None and history.status == EventProcessingStatus.SUCCEEDED:
            self.queue.ack(message)
            return True

        if history is None:
            history = EventProcessingHistory(
                event_id=message.event_id,
                event_type=message.event_type,
                status=EventProcessingStatus.PROCESSING,
                attempts=0,
            )
            self.db.add(history)
            self.db.flush()

        history.attempts += 1
        history.status = EventProcessingStatus.PROCESSING
        history.last_error = None

        # Persist the attempt before business processing. This allows a
        # redelivered SQS message to increment the same event history.
        self.db.commit()

        try:
            # The business operation and success status are committed together.
            # If the operation fails, the savepoint rolls back its partial writes.
            with self.db.begin_nested():
                self._handle(message)

                history.status = EventProcessingStatus.SUCCEEDED
                history.processed_at = datetime.now(UTC).isoformat()
                history.last_error = None

                self.db.flush()

            self.db.commit()

        except Exception as exc:
            self.db.rollback()

            history = self.db.scalar(
                select(EventProcessingHistory).where(
                    EventProcessingHistory.event_id == message.event_id
                )
            )

            if history is not None:
                history.status = EventProcessingStatus.FAILED
                history.last_error = str(exc)
                self.db.commit()

            # LocalQueue removes a message when received, so it needs an
            # explicit retry. SQS must not be republished here: leaving the
            # original unacknowledged lets its visibility timeout and DLQ
            # redrive policy control retries.
            if (
                isinstance(self.queue, LocalQueue)
                and history is not None
                and history.attempts < self.max_attempts
            ):
                self.queue.publish(message)

            return True

        # Acknowledge only after the database transaction succeeds.
        # If acknowledgement fails, redelivery is safe because the history
        # row already records successful processing.
        self.queue.ack(message)

        return True

    def _handle(self, message: QueueMessage) -> None:
        if not message.event_type:
            raise ValueError("event_type_required")

        if message.event_type == "test.fail" and message.payload.get("fail") is True:
            raise RuntimeError("simulated_worker_failure")

        if message.event_type.startswith("payment."):
            self._handle_payment_event(message)
            return

        raise ValueError(f"unsupported_event_type:{message.event_type}")

    def _handle_payment_event(self, message: QueueMessage) -> None:
        payment_id = message.payload.get("payment_id")

        if not payment_id:
            raise ValueError("payment_event_missing_payment_id")

        try:
            payment_uuid = UUID(str(payment_id))
        except ValueError as exc:
            raise ValueError("invalid_payment_id") from exc

        payment = self.db.get(PaymentInstruction, payment_uuid)

        if payment is None:
            raise ValueError("payment_not_found_for_event")

        expected_state = message.event_type.removeprefix("payment.").upper()

        if payment.state.value != expected_state:
            raise ValueError(
                "payment_event_state_mismatch:"
                f"expected={expected_state},actual={payment.state.value}"
            )

        if payment.state == PaymentState.SUCCEEDED:
            journal.post_payment_success(self.db, payment)
            return

        if payment.state == PaymentState.REVERSED:
            journal.post_payment_reversal(self.db, payment)
            return

        # These states are meaningful events but do not create a cash journal.
        if payment.state in {
            PaymentState.FAILED,
            PaymentState.UNKNOWN,
            PaymentState.UNDER_REVIEW,
        }:
            return

        raise ValueError(f"payment_state_not_processable:{payment.state.value}")

    def drain(self, limit: int = 100) -> int:
        processed = 0

        while processed < limit and self.process_one():
            processed += 1

        return processed
