"""Queue port plus memory and SQS adapters."""

from .base import ClaimQueue
from .memory import InMemoryQueue


def build_queue(settings) -> ClaimQueue:
    """Pick the adapter named by ``settings.queue_backend``."""
    if settings.queue_backend == "sqs":
        from .sqs import SqsQueue

        return SqsQueue(queue_url=settings.sqs_queue_url, region=settings.aws_region)
    return InMemoryQueue()


__all__ = ["ClaimQueue", "InMemoryQueue", "build_queue"]
