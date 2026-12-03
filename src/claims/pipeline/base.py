from typing import Protocol, runtime_checkable


@runtime_checkable
class Workflow(Protocol):
    """Starts a pipeline execution for one claim and returns an execution id."""

    def start(self, claim_id: str) -> str:
        """Begin processing ``claim_id``; return an opaque execution identifier."""
        ...
