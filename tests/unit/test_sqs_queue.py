# Batch 14 — SQS adapter tests

from app.integrations.sqs_queue import SqsQueue
from app.workers.local_queue import QueueMessage


class FakeSqsClient:
    def __init__(self) -> None:
        self.sent = []
        self.received = []
        self.deleted = []

    def send_message(self, **kwargs):
        self.sent.append(kwargs)

    def receive_message(self, **kwargs):
        self.received.append(kwargs)

        return {
            "Messages": [
                {
                    "Body": (
                        '{"event_id":"evt-1","event_type":"delivery.created","payload":{"value":7}}'
                    ),
                    "ReceiptHandle": "receipt-1",
                }
            ]
        }

    def delete_message(self, **kwargs):
        self.deleted.append(kwargs)


def test_sqs_queue_serializes_receives_and_acknowledges_messages() -> None:
    client = FakeSqsClient()

    queue = SqsQueue(
        "https://sqs.example/queue",
        client=client,
    )

    queue.publish(
        QueueMessage(
            "evt-2",
            "delivery.created",
            {"value": 8},
        )
    )

    received = queue.receive()

    assert received is not None
    assert received.event_id == "evt-1"
    assert received.event_type == "delivery.created"
    assert received.payload == {"value": 7}
    assert received.receipt_handle == "receipt-1"

    queue.ack(received)

    assert client.sent[0]["QueueUrl"].endswith("/queue")
    assert client.received[0]["WaitTimeSeconds"] == 20
    assert client.received[0]["MaxNumberOfMessages"] == 1
    assert client.deleted[0]["ReceiptHandle"] == "receipt-1"
