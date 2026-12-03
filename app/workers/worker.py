# Batch 8 — asynchronous worker and retry processing
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import EventProcessingHistory, EventProcessingStatus
from app.workers.local_queue import LocalQueue, QueueMessage


class LocalWorker:
    def __init__(self, db: Session, queue: LocalQueue, max_attempts: int = 3) -> None:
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
        if history and history.status == EventProcessingStatus.SUCCEEDED:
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
        try:
            self._handle(message)
            history.status = EventProcessingStatus.SUCCEEDED
            history.processed_at = datetime.now(UTC).isoformat()
            history.last_error = None
            self.db.commit()
            self.queue.ack(message)
        except Exception as exc:
            history.status = EventProcessingStatus.FAILED
            history.last_error = str(exc)
            self.db.commit()
            if history.attempts < self.max_attempts:
                self.queue.publish(message)
        return True

    def _handle(self, message: QueueMessage) -> None:
        if message.event_type == "test.fail" and message.payload.get("fail") is True:
            raise RuntimeError("simulated_worker_failure")
        if not message.event_type:
            raise ValueError("event_type_required")

    def drain(self, limit: int = 100) -> int:
        processed = 0
        while processed < limit and self.process_one():
            processed += 1
        return processed
