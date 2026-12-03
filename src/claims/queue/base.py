from typing import Protocol, runtime_checkable


@runtime_checkable
class ClaimQueue(Protocol):
    """FIFO hand-off of claim ids to a worker."""

    def publish(self, claim_id: str) -> None:
        """Enqueue ``claim_id``."""
        ...

    def consume(self) -> str | None:
        """Dequeue one claim id, or None when empty."""
        ...
