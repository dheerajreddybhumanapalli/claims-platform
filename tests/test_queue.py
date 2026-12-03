import boto3
from moto import mock_aws

from claims.queue.memory import InMemoryQueue
from claims.queue.sqs import SqsQueue


def test_memory_fifo():
    q = InMemoryQueue()
    q.publish("c1")
    q.publish("c2")
    assert len(q) == 2
    assert q.consume() == "c1"
    assert q.consume() == "c2"
    assert q.consume() is None


@mock_aws
def test_sqs_fifo():
    client = boto3.client("sqs", region_name="us-east-1")
    client.create_queue(QueueName="claims")
    url = client.get_queue_url(QueueName="claims")["QueueUrl"]

    q = SqsQueue(queue_url=url, region="us-east-1")
    q.publish("c1")

    assert q.consume() == "c1"


def test_sqs_requires_url():
    import pytest

    with pytest.raises(ValueError):
        SqsQueue(queue_url="")


def test_build_queue_selects_memory():
    from claims.config import Settings
    from claims.queue import build_queue

    assert isinstance(build_queue(Settings()), InMemoryQueue)
