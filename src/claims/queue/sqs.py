"""Amazon SQS adapter."""

import json

import boto3


class SqsQueue:
    def __init__(self, queue_url: str, region: str = "us-east-1"):
        if not queue_url:
            raise ValueError("SqsQueue requires a queue_url")
        self.queue_url = queue_url
        self.client = boto3.client("sqs", region_name=region)

    def publish(self, claim_id: str) -> None:
        self.client.send_message(
            QueueUrl=self.queue_url, MessageBody=json.dumps({"claim_id": claim_id})
        )

    def consume(self) -> str | None:
        resp = self.client.receive_message(
            QueueUrl=self.queue_url, MaxNumberOfMessages=1, WaitTimeSeconds=0
        )
        messages = resp.get("Messages", [])
        if not messages:
            return None
        msg = messages[0]
        self.client.delete_message(QueueUrl=self.queue_url, ReceiptHandle=msg["ReceiptHandle"])
        return json.loads(msg["Body"])["claim_id"]
