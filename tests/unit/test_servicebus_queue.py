# Batch 15 — Azure Service Bus adapter tests

import json

import pytest
from azure.servicebus import ServiceBusMessage

from app.integrations.servicebus_queue import ServiceBusQueue
from app.workers.local_queue import QueueMessage


class FakeSender:
    def __init__(self) -> None:
        self.sent = []
        self.closed = False

    def send_messages(self, message):
        self.sent.append(message)

    def close(self):
        self.closed = True


class FakeReceiver:
    def __init__(self) -> None:
        self.messages = []
        self.received = []
        self.completed = []
        self.closed = False

    def receive_messages(self, **kwargs):
        self.received.append(kwargs)
        messages = self.messages[:1]
        self.messages = self.messages[1:]
        return messages

    def complete_message(self, message):
        self.completed.append(message)

    def close(self):
        self.closed = True


class FakeClient:
    def __init__(self) -> None:
        self.sender = FakeSender()
        self.receiver = FakeReceiver()
        self.sender_queue_names = []
        self.receiver_queue_names = []
        self.closed = False

    def get_queue_sender(self, **kwargs):
        self.sender_queue_names.append(kwargs)
        return self.sender

    def get_queue_receiver(self, **kwargs):
        self.receiver_queue_names.append(kwargs)
        return self.receiver

    def close(self):
        self.closed = True


class FakeReceivedMessage:
    def __init__(self, body):
        self.body = body


def make_queue():
    client = FakeClient()

    queue = ServiceBusQueue(
        fully_qualified_namespace="agriflow.servicebus.windows.net",
        queue_name="agriflow-events",
        client=client,
    )

    return queue, client


def test_servicebus_queue_publishes_serialized_message() -> None:
    queue, client = make_queue()

    queue.publish(
        QueueMessage(
            event_id="evt-1",
            event_type="payment.succeeded",
            payload={"payment_id": "payment-123"},
        )
    )

    assert len(client.sender.sent) == 1

    sent = client.sender.sent[0]

    assert isinstance(sent, ServiceBusMessage)
    assert sent.message_id == "evt-1"
    assert sent.subject == "payment.succeeded"
    assert sent.content_type == "application/json"

    assert json.loads(str(sent)) == {
        "event_id": "evt-1",
        "event_type": "payment.succeeded",
        "payload": {"payment_id": "payment-123"},
    }


def test_servicebus_queue_receives_and_completes_message() -> None:
    queue, client = make_queue()

    raw_message = FakeReceivedMessage(
        json.dumps(
            {
                "event_id": "evt-2",
                "event_type": "delivery.created",
                "payload": {"value": 7},
            }
        )
    )

    client.receiver.messages.append(raw_message)

    received = queue.receive()

    assert received is not None
    assert received.event_id == "evt-2"
    assert received.event_type == "delivery.created"
    assert received.payload == {"value": 7}
    assert received.receipt_handle is not None

    queue.ack(received)

    assert client.receiver.completed == [raw_message]
    assert client.receiver.received[0]["max_message_count"] == 1
    assert client.receiver.received[0]["max_wait_time"] == 20


def test_servicebus_queue_decodes_chunked_iterable_body() -> None:
    queue, client = make_queue()

    encoded = json.dumps(
        {
            "event_id": "evt-chunks",
            "event_type": "payment.succeeded",
            "payload": {"payment_id": "payment-456"},
        }
    ).encode("utf-8")

    chunks = [encoded[:10], encoded[10:25], encoded[25:]]
    raw_message = FakeReceivedMessage(iter(chunks))
    client.receiver.messages.append(raw_message)

    received = queue.receive()

    assert received is not None
    assert received.event_id == "evt-chunks"
    assert received.event_type == "payment.succeeded"
    assert received.payload == {"payment_id": "payment-456"}


def test_servicebus_queue_returns_none_when_empty() -> None:
    queue, _ = make_queue()

    assert queue.receive() is None


def test_servicebus_queue_does_not_complete_malformed_message() -> None:
    queue, client = make_queue()

    raw_message = FakeReceivedMessage('{"event_id":')
    client.receiver.messages.append(raw_message)

    with pytest.raises(ValueError, match="invalid_servicebus_message"):
        queue.receive()

    assert client.receiver.completed == []


def test_servicebus_queue_rejects_non_object_payload() -> None:
    queue, client = make_queue()

    raw_message = FakeReceivedMessage(
        json.dumps(
            {
                "event_id": "evt-3",
                "event_type": "delivery.created",
                "payload": ["not", "an", "object"],
            }
        )
    )

    client.receiver.messages.append(raw_message)

    with pytest.raises(ValueError, match="invalid_servicebus_message"):
        queue.receive()

    assert client.receiver.completed == []


def test_servicebus_queue_rejects_missing_receipt_handle() -> None:
    queue, _ = make_queue()

    message = QueueMessage(
        event_id="evt-4",
        event_type="delivery.created",
        payload={},
    )

    with pytest.raises(
        ValueError,
        match="servicebus_receipt_handle_required_for_ack",
    ):
        queue.ack(message)


def test_servicebus_queue_rejects_unknown_receipt_handle() -> None:
    queue, _ = make_queue()

    message = QueueMessage(
        event_id="evt-5",
        event_type="delivery.created",
        payload={},
        receipt_handle="unknown-token",
    )

    with pytest.raises(
        ValueError,
        match="servicebus_receipt_handle_not_found",
    ):
        queue.ack(message)


def test_servicebus_queue_closes_clients() -> None:
    queue, client = make_queue()

    queue.close()

    assert client.sender.closed
    assert client.receiver.closed
    assert client.closed


def test_servicebus_queue_requires_namespace_and_queue_name() -> None:
    client = FakeClient()

    with pytest.raises(ValueError, match="servicebus_namespace_required"):
        ServiceBusQueue("", "agriflow-events", client=client)

    with pytest.raises(ValueError, match="servicebus_queue_name_required"):
        ServiceBusQueue(
            "agriflow.servicebus.windows.net",
            "",
            client=client,
        )