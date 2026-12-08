# Batch 15 — Azure Service Bus queue adapter using Peek-Lock

import json
from typing import Any
from uuid import uuid4

from azure.servicebus import ServiceBusMessage

from app.workers.local_queue import QueueMessage


class ServiceBusQueue:
    """Azure Service Bus implementation of the AgriFlow queue boundary."""

    def __init__(
        self,
        fully_qualified_namespace: str,
        queue_name: str,
        client: Any | None = None,
    ) -> None:
        if not fully_qualified_namespace:
            raise ValueError("servicebus_namespace_required")

        if not queue_name:
            raise ValueError("servicebus_queue_name_required")

        self._credential = None

        if client is None:
            from azure.identity import DefaultAzureCredential
            from azure.servicebus import ServiceBusClient

            self._credential = DefaultAzureCredential()
            client = ServiceBusClient(
                fully_qualified_namespace=fully_qualified_namespace,
                credential=self._credential,
            )

        self.client = client
        self.queue_name = queue_name

        # Keep these clients alive for the lifetime of this adapter.
        self.sender = self.client.get_queue_sender(
            queue_name=self.queue_name,
        )

        # Peek-Lock is the default receive mode. Do not use Receive-and-Delete.
        self.receiver = self.client.get_queue_receiver(
            queue_name=self.queue_name,
            max_wait_time=20,
        )

        self._in_flight: dict[str, Any] = {}

    def publish(self, message: QueueMessage) -> None:
        body = {
            "event_id": message.event_id,
            "event_type": message.event_type,
            "payload": message.payload,
        }

        servicebus_message = ServiceBusMessage(
            json.dumps(body, separators=(",", ":")),
            content_type="application/json",
            message_id=message.event_id,
            subject=message.event_type,
        )

        self.sender.send_messages(servicebus_message)

    @staticmethod
    def _decode_body(raw_message: Any) -> dict[str, Any]:
        body = raw_message.body

        if isinstance(body, str):
            decoded = body

        elif isinstance(body, (bytes, bytearray)):
            decoded = bytes(body).decode("utf-8")

        else:
            # Azure Service Bus SDK message bodies may be iterable byte chunks.
            decoded = b"".join(body).decode("utf-8")

        parsed = json.loads(decoded)

        if not isinstance(parsed, dict):
            raise ValueError("servicebus_message_body_must_be_an_object")

        return parsed

    def receive(self) -> QueueMessage | None:
        messages = self.receiver.receive_messages(
            max_message_count=1,
            max_wait_time=20,
        )

        if not messages:
            return None

        raw_message = messages[0]

        try:
            body = self._decode_body(raw_message)

            event_id = str(body["event_id"])
            event_type = str(body["event_type"])
            payload = body.get("payload", {})

            if not event_id or not event_type:
                raise ValueError("servicebus_event_fields_required")

            if not isinstance(payload, dict):
                raise ValueError("event_payload_must_be_an_object")

        except (
            KeyError,
            TypeError,
            UnicodeDecodeError,
            json.JSONDecodeError,
            ValueError,
        ) as exc:
            # Leave malformed messages locked but uncompleted.
            # Service Bus delivery-count and DLQ policy handle repeated failures.
            raise ValueError("invalid_servicebus_message") from exc

        receipt_token = str(uuid4())
        self._in_flight[receipt_token] = raw_message

        return QueueMessage(
            event_id=event_id,
            event_type=event_type,
            payload=payload,
            receipt_handle=receipt_token,
        )

    def ack(self, message: QueueMessage) -> None:
        if not message.receipt_handle:
            raise ValueError("servicebus_receipt_handle_required_for_ack")

        raw_message = self._in_flight.get(message.receipt_handle)

        if raw_message is None:
            raise ValueError("servicebus_receipt_handle_not_found")

        # Remove the message from the queue only after successful processing.
        self.receiver.complete_message(raw_message)

        # Retain the in-flight entry if completion raises an exception.
        del self._in_flight[message.receipt_handle]

    def close(self) -> None:
        """Release the SDK clients and credentials."""

        try:
            self.sender.close()
        finally:
            try:
                self.receiver.close()
            finally:
                try:
                    self.client.close()
                finally:
                    if self._credential is not None:
                        self._credential.close()
