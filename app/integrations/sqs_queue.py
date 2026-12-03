# Batch 14 — AWS SQS queue adapter
import json
from typing import Any

from app.workers.local_queue import QueueMessage


class SqsQueue:
    """AWS SQS implementation of the queue boundary used by the worker."""

    def __init__(self, queue_url: str, client: Any | None = None) -> None:
        if client is None:
            import boto3

            client = boto3.client("sqs")
        self.queue_url = queue_url
        self.client = client

    def publish(self, message: QueueMessage) -> None:
        self.client.send_message(
            QueueUrl=self.queue_url,
            MessageBody=json.dumps(
                {
                    "event_id": message.event_id,
                    "event_type": message.event_type,
                    "payload": message.payload,
                },
                separators=(",", ":"),
            ),
        )

    def receive(self) -> QueueMessage | None:
        response = self.client.receive_message(
            QueueUrl=self.queue_url,
            MaxNumberOfMessages=1,
            WaitTimeSeconds=0,
        )
        messages = response.get("Messages", [])
        if not messages:
            return None
        raw = json.loads(messages[0]["Body"])
        return QueueMessage(
            event_id=str(raw["event_id"]),
            event_type=str(raw["event_type"]),
            payload=dict(raw.get("payload", {})),
            receipt_handle=messages[0]["ReceiptHandle"],
        )

    def ack(self, message: QueueMessage) -> None:
        if message.receipt_handle:
            self.client.delete_message(
                QueueUrl=self.queue_url,
                ReceiptHandle=message.receipt_handle,
            )
