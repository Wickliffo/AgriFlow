# Batch 8 — worker process entrypoint

import time

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.integrations.sqs_queue import SqsQueue
from app.services.outbox import publish_pending
from app.workers.local_queue import LocalQueue
from app.workers.worker import LocalWorker


def create_queue() -> LocalQueue | SqsQueue:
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

    raise RuntimeError(f"unsupported_queue_backend:{settings.queue_backend}")


def run_once() -> int:
    queue = create_queue()

    with SessionLocal() as session:
        published = publish_pending(session, queue)

        worker = LocalWorker(
            db=session,
            queue=queue,
            max_attempts=5,
        )

        worker.drain()

    return published


def run_forever(interval_seconds: float = 2.0) -> None:
    while True:
        try:
            run_once()
        except Exception:
            # Keep the worker process alive after transient database or
            # queue errors. The exception is still visible in container logs.
            import logging

            logging.getLogger(__name__).exception("worker_iteration_failed")

        time.sleep(interval_seconds)


if __name__ == "__main__":
    run_forever()
