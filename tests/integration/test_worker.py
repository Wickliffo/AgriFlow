# Batch 8 — worker retry and idempotency tests
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.models import Base, EventProcessingHistory, EventProcessingStatus, OutboxEvent
from app.services.outbox import publish_pending
from app.workers.local_queue import LocalQueue, QueueMessage
from app.workers.worker import LocalWorker


def test_outbox_publisher_and_worker_are_idempotent() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    queue = LocalQueue()

    with Session(engine) as session:
        event = OutboxEvent(
            event_type="payment.succeeded",
            aggregate_type="payment_instruction",
            aggregate_id="payment-001",
            payload={"payment_id": "payment-001", "state": "SUCCEEDED"},
        )
        session.add(event)
        session.commit()

        assert publish_pending(session, queue) == 1
        assert publish_pending(session, queue) == 0
        worker = LocalWorker(session, queue)
        assert worker.drain() == 1
        assert worker.drain() == 0

        history = session.scalar(
            select(EventProcessingHistory).where(EventProcessingHistory.event_id == str(event.id))
        )
        assert history is not None
        assert history.status == EventProcessingStatus.SUCCEEDED
        assert history.attempts == 1


def test_worker_retries_failed_messages_with_a_bound() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    queue = LocalQueue()
    queue.publish(
        QueueMessage(event_id="failure-001", event_type="test.fail", payload={"fail": True})
    )

    with Session(engine) as session:
        worker = LocalWorker(session, queue, max_attempts=2)
        assert worker.drain(limit=10) == 2
        history = session.scalar(
            select(EventProcessingHistory).where(EventProcessingHistory.event_id == "failure-001")
        )
        assert history is not None
        assert history.status == EventProcessingStatus.FAILED
        assert history.attempts == 2
        assert len(queue) == 0
