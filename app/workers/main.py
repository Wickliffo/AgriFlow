# Batch 8 — worker process entrypoint

import logging
import time

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.integrations.servicebus_queue import ServiceBusQueue
from app.integrations.sqs_queue import SqsQueue
from app.services.outbox import publish_pending
from app.workers.local_queue import LocalQueue, QueueBackend
from app.workers.worker import LocalWorker

logger = logging.getLogger(__name__)


def create_queue() -> QueueBackend:
    settings = get_settings()

    if settings.queue_backend == "local":
        return LocalQueue()

    if settings.queue_backend == "sqs":
        if not settings.sqs_queue_url:
            raise RuntimeError("QUEUE_BACKEND is sqs but SQS_QUEUE_URL is not configured")

        return SqsQueue(
            queue_url=settings.sqs_queue_url,
            region_name=settings.aws_region,
        )

    if settings.queue_backend == "servicebus":
        if not settings.servicebus_fully_qualified_namespace:
            raise RuntimeError(
                "QUEUE_BACKEND is servicebus but "
                "SERVICEBUS_FULLY_QUALIFIED_NAMESPACE is not configured"
            )

        if not settings.servicebus_queue_name:
            raise RuntimeError(
                "QUEUE_BACKEND is servicebus but SERVICEBUS_QUEUE_NAME is not configured"
            )

        return ServiceBusQueue(
            fully_qualified_namespace=settings.servicebus_fully_qualified_namespace,
            queue_name=settings.servicebus_queue_name,
        )

    raise RuntimeError(f"unsupported_queue_backend:{settings.queue_backend}")


def _close_queue(queue: QueueBackend | None) -> None:
    if queue is None:
        return

    close = getattr(queue, "close", None)
    if callable(close):
        try:
            close()
        except Exception:
            logger.exception("worker_queue_close_failed")


def run_once(queue: QueueBackend | None = None) -> int:
    owns_queue = queue is None
    active_queue = queue if queue is not None else create_queue()

    try:
        with SessionLocal() as session:
            published = publish_pending(session, active_queue)

            worker = LocalWorker(
                db=session,
                queue=active_queue,
                max_attempts=5,
            )

            worker.drain()

        return published

    finally:
        if owns_queue:
            _close_queue(active_queue)


def run_forever(interval_seconds: float = 2.0) -> None:
    queue: QueueBackend | None = None

    try:
        while True:
            try:
                if queue is None:
                    queue = create_queue()

                run_once(queue=queue)
            except Exception:
                logger.exception("worker_iteration_failed")
                # Reset a potentially unhealthy client/connection so the next
                # iteration re-initializes cleanly.
                _close_queue(queue)
                queue = None

            time.sleep(interval_seconds)
    finally:
        _close_queue(queue)


if __name__ == "__main__":
    run_forever()