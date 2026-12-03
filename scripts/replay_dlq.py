# Batch 16 — controlled DLQ inspection and replay utility
"""Replay messages from an AgriFlow SQS DLQ after investigation."""

import argparse
import json
import os
from typing import Any


def replay(dlq_url: str, target_url: str, limit: int, apply: bool) -> int:
    import boto3

    client = boto3.client("sqs", region_name=os.getenv("AWS_REGION"))
    response = client.receive_message(
        QueueUrl=dlq_url,
        MaxNumberOfMessages=min(limit, 10),
        WaitTimeSeconds=0,
        VisibilityTimeout=30,
    )
    messages = response.get("Messages", [])
    for message in messages:
        body: Any = json.loads(message["Body"])
        print(json.dumps({"message_id": message.get("MessageId"), "body": body}, sort_keys=True))
        if apply:
            client.send_message(QueueUrl=target_url, MessageBody=message["Body"])
            client.delete_message(QueueUrl=dlq_url, ReceiptHandle=message["ReceiptHandle"])
    return len(messages)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dlq-url", required=True)
    parser.add_argument("--target-url", required=True)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument(
        "--apply", action="store_true", help="publish and delete; default is dry-run"
    )
    args = parser.parse_args()
    count = replay(args.dlq_url, args.target_url, args.limit, args.apply)
    mode = "replayed" if args.apply else "inspected"
    print(f"{mode} {count} DLQ message(s)")


if __name__ == "__main__":
    main()
