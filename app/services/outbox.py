# Batch 7 — transactional outbox publishing

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import OutboxEvent
from app.workers.local_queue import QueueBackend, QueueMessage


def publish_pending(
    db: Session,
    queue: QueueBackend,
    limit: int = 100,
) -> int:
    events = db.scalars(
        select(OutboxEvent)
        .where(OutboxEvent.published_at.is_(None))
        .order_by(OutboxEvent.created_at)
        .limit(limit)
    ).all()

    published = 0

    for event in events:
        try:
            queue.publish(
                QueueMessage(
                    event_id=str(event.id),
                    event_type=event.event_type,
                    payload=event.payload,
                )
            )

            event.attempts += 1
            event.published_at = datetime.now(UTC).isoformat()
            event.last_error = None
            published += 1

        except Exception as exc:
            event.attempts += 1
            event.last_error = str(exc)

    db.commit()
    return published
