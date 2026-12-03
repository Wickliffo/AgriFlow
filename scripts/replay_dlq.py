# Batch 16 — controlled DLQ inspection and replay utility

"""Inspect DLQ metadata or explicitly replay messages after investigation."""

import argparse
import json
import os
from typing import Any


def inspect(dlq_url: str) -> int:
    import boto3

    client = boto3.client(
        "sqs",
        region_name=os.getenv("AWS_REGION"),
    )

    response = client.get_queue_attributes(
        QueueUrl=dlq_url,
        AttributeNames=[
            "ApproximateNumberOfMessages",
            "ApproximateNumberOfMessagesNotVisible",
        ],
    )

    attributes = response.get("Attributes", {})

    visible = int(attributes.get("ApproximateNumberOfMessages", "0"))

    in_flight = int(attributes.get("ApproximateNumberOfMessagesNotVisible", "0"))

    print(
        json.dumps(
            {
                "visible_messages": visible,
                "in_flight_messages": in_flight,
                "inspection": "metadata_only",
            },
            indent=2,
            sort_keys=True,
        )
    )

    return visible


def replay(
    dlq_url: str,
    target_url: str,
    limit: int,
) -> int:
    import boto3

    if limit < 1:
        raise ValueError("limit_must_be_positive")

    client = boto3.client(
        "sqs",
        region_name=os.getenv("AWS_REGION"),
    )

    response = client.receive_message(
        QueueUrl=dlq_url,
        MaxNumberOfMessages=min(limit, 10),
        WaitTimeSeconds=0,
        VisibilityTimeout=30,
    )

    messages = response.get("Messages", [])
    replayed = 0

    for message in messages:
        body: Any = json.loads(message["Body"])

        print(
            json.dumps(
                {
                    "message_id": message.get("MessageId"),
                    "event_id": body.get("event_id"),
                    "event_type": body.get("event_type"),
                },
                sort_keys=True,
            )
        )

        # Send first. Delete from DLQ only after the target queue accepts it.
        client.send_message(
            QueueUrl=target_url,
            MessageBody=message["Body"],
        )

        client.delete_message(
            QueueUrl=dlq_url,
            ReceiptHandle=message["ReceiptHandle"],
        )

        replayed += 1

    return replayed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        "--dlq-url",
        required=True,
    )

    parser.add_argument(
        "--target-url",
        help="Required only when --apply is specified.",
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=10,
    )

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Explicitly receive, publish and delete replayed messages.",
    )

    args = parser.parse_args()

    if args.apply:
        if not args.target_url:
            parser.error("--target-url is required with --apply")

        count = replay(
            args.dlq_url,
            args.target_url,
            args.limit,
        )

        print(f"replayed {count} DLQ message(s)")

    else:
        count = inspect(args.dlq_url)
        print(f"inspected DLQ metadata; approximately {count} visible message(s)")


if __name__ == "__main__":
    main()
