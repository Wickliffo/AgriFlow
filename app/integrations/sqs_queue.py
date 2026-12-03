# Batch 14 — AWS SQS queue adapter with long polling

import json
from typing import Any

from app.workers.local_queue import QueueMessage


class SqsQueue:
    """AWS SQS implementation of the AgriFlow queue boundary."""

    def __init__(
        self,
        queue_url: str,
        client: Any | None = None,
        region_name: str | None = None,
    ) -> None:
        if not queue_url:
            raise ValueError("sqs_queue_url_required")

        if client is None:
            import boto3

            client = boto3.client(
                "sqs",
                region_name=region_name,
            )

        self.queue_url = queue_url
        self.client = client

    def publish(self, message: QueueMessage) -> None:
        body = {
            "event_id": message.event_id,
            "event_type": message.event_type,
            "payload": message.payload,
        }

        self.client.send_message(
            QueueUrl=self.queue_url,
            MessageBody=json.dumps(
                body,
                separators=(",", ":"),
            ),
        )

    def receive(self) -> QueueMessage | None:
        response = self.client.receive_message(
            QueueUrl=self.queue_url,
            MaxNumberOfMessages=1,
            WaitTimeSeconds=20,
            MessageAttributeNames=["All"],
            AttributeNames=["ApproximateReceiveCount"],
        )

        messages = response.get("Messages", [])

        if not messages:
            return None

        raw_message = messages[0]

        try:
            body = json.loads(raw_message["Body"])

            event_id = str(body["event_id"])
            event_type = str(body["event_type"])
            payload = body.get("payload", {})

            if not isinstance(payload, dict):
                raise ValueError("event_payload_must_be_an_object")

        except (KeyError, TypeError, json.JSONDecodeError, ValueError) as exc:
            # Do not delete malformed messages. SQS redrive policy should
            # eventually move repeatedly failing messages to the DLQ.
            raise ValueError("invalid_sqs_message") from exc

        return QueueMessage(
            event_id=event_id,
            event_type=event_type,
            payload=payload,
            receipt_handle=raw_message["ReceiptHandle"],
        )

    def ack(self, message: QueueMessage) -> None:
        if not message.receipt_handle:
            raise ValueError("sqs_receipt_handle_required_for_ack")

        self.client.delete_message(
            QueueUrl=self.queue_url,
            ReceiptHandle=message.receipt_handle,
        )
