# Batch 8 — local queue abstraction and shared queue contract

from collections import deque
from dataclasses import dataclass
from threading import Lock
from typing import Any, Protocol


@dataclass(frozen=True)
class QueueMessage:
    event_id: str
    event_type: str
    payload: dict[str, Any]
    receipt_handle: str | None = None


class QueueBackend(Protocol):
    """Common interface implemented by local and cloud queue adapters."""

    def publish(self, message: QueueMessage) -> None: ...

    def receive(self) -> QueueMessage | None: ...

    def ack(self, message: QueueMessage) -> None: ...


class LocalQueue:
    def __init__(self) -> None:
        self._messages: deque[QueueMessage] = deque()
        self._lock = Lock()

    def publish(self, message: QueueMessage) -> None:
        with self._lock:
            self._messages.append(message)

    def receive(self) -> QueueMessage | None:
        with self._lock:
            return self._messages.popleft() if self._messages else None

    def ack(self, message: QueueMessage) -> None:
        del message

    def __len__(self) -> int:
        with self._lock:
            return len(self._messages)
