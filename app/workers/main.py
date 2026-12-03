# Batch 8 — worker process entrypoint
import os

from app.db.session import SessionLocal
from app.integrations.sqs_queue import SqsQueue
from app.services.outbox import publish_pending
from app.workers.local_queue import LocalQueue
from app.workers.worker import LocalWorker


def create_queue() -> LocalQueue | SqsQueue:
    queue_url = os.getenv("QUEUE_URL")
    return SqsQueue(queue_url) if queue_url else LocalQueue()


def run_once() -> int:
    queue = create_queue()
    with SessionLocal() as session:
        published = publish_pending(session, queue)
        LocalWorker(session, queue).drain()
    return published


def run_forever(interval_seconds: float = 2.0) -> None:
    import time

    while True:
        run_once()
        time.sleep(interval_seconds)


if __name__ == "__main__":
    run_forever()
