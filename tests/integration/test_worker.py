# Batch 8 — worker retry, financial processing and idempotency tests

from decimal import Decimal

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.models import (
    Base,
    CollectionCentre,
    Cooperative,
    EventProcessingHistory,
    EventProcessingStatus,
    Farmer,
    JournalEntry,
    OutboxEvent,
    PaymentInstruction,
    PaymentState,
    ProduceDelivery,
)
from app.services.outbox import publish_pending
from app.workers.local_queue import LocalQueue, QueueMessage
from app.workers.worker import LocalWorker


def create_successful_payment(session: Session) -> PaymentInstruction:
    cooperative = Cooperative(
        external_reference="WORKER-COOP",
        name="Worker Cooperative",
    )

    farmer = Farmer(
        external_reference="WORKER-FARM",
        full_name="Worker Farmer",
        phone_number="+254700000020",
        cooperative=cooperative,
    )

    centre = CollectionCentre(
        external_reference="WORKER-CENTRE",
        name="Worker Centre",
        cooperative=cooperative,
    )

    delivery = ProduceDelivery(
        farmer=farmer,
        collection_centre=centre,
        delivery_reference="WORKER-DELIVERY",
        recorded_at="2026-01-01T00:00:00+00:00",
        total_value=Decimal("250"),
    )

    payment = PaymentInstruction(
        delivery=delivery,
        idempotency_key="worker-payment-key",
        amount=Decimal("250"),
        currency="KES",
        recipient_phone=farmer.phone_number,
        state=PaymentState.SUCCEEDED,
    )

    session.add(payment)
    session.flush()

    return payment


def test_outbox_worker_posts_payment_journal_idempotently() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    queue = LocalQueue()

    with Session(engine) as session:
        payment = create_successful_payment(session)

        event = OutboxEvent(
            event_type="payment.succeeded",
            aggregate_type="payment_instruction",
            aggregate_id=str(payment.id),
            payload={
                "payment_id": str(payment.id),
                "state": "SUCCEEDED",
            },
        )

        session.add(event)
        session.commit()

        event_id = str(event.id)

        assert publish_pending(session, queue) == 1
        assert publish_pending(session, queue) == 0

        worker = LocalWorker(session, queue)

        assert worker.drain() == 1
        assert worker.drain() == 0

        history = session.scalar(
            select(EventProcessingHistory).where(EventProcessingHistory.event_id == event_id)
        )

        assert history is not None
        assert history.status == EventProcessingStatus.SUCCEEDED
        assert history.attempts == 1

        journals = session.scalars(
            select(JournalEntry).where(JournalEntry.entry_reference == f"PAYMENT-{payment.id}")
        ).all()

        assert len(journals) == 1

        # Simulate SQS redelivery of the same event.
        queue.publish(
            QueueMessage(
                event_id=event_id,
                event_type="payment.succeeded",
                payload={
                    "payment_id": str(payment.id),
                    "state": "SUCCEEDED",
                },
            )
        )

        assert worker.drain() == 1

        # A repeated event must not create another journal.
        journals_after_redelivery = session.scalars(
            select(JournalEntry).where(JournalEntry.entry_reference == f"PAYMENT-{payment.id}")
        ).all()

        assert len(journals_after_redelivery) == 1

    engine.dispose()


def test_worker_retries_failed_local_messages_with_a_bound() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    queue = LocalQueue()

    queue.publish(
        QueueMessage(
            event_id="failure-001",
            event_type="test.fail",
            payload={"fail": True},
        )
    )

    with Session(engine) as session:
        worker = LocalWorker(
            session,
            queue,
            max_attempts=2,
        )

        assert worker.drain(limit=10) == 2

        history = session.scalar(
            select(EventProcessingHistory).where(EventProcessingHistory.event_id == "failure-001")
        )

        assert history is not None
        assert history.status == EventProcessingStatus.FAILED
        assert history.attempts == 2
        assert len(queue) == 0

    engine.dispose()


def test_worker_rejects_unknown_event_types() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    queue = LocalQueue()

    queue.publish(
        QueueMessage(
            event_id="unknown-event-001",
            event_type="unrecognised.event",
            payload={},
        )
    )

    with Session(engine) as session:
        worker = LocalWorker(
            session,
            queue,
            max_attempts=1,
        )

        assert worker.drain(limit=5) == 1

        history = session.scalar(
            select(EventProcessingHistory).where(
                EventProcessingHistory.event_id == "unknown-event-001"
            )
        )

        assert history is not None
        assert history.status == EventProcessingStatus.FAILED
        assert "unsupported_event_type" in history.last_error

    engine.dispose()
