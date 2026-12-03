from typing import Protocol, runtime_checkable


@runtime_checkable
class BlobStore(Protocol):
    """Key -> bytes object store."""

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        """Store ``data`` under ``key`` and return the key."""
        ...

    def get(self, key: str) -> bytes:
        """Return the bytes stored under ``key``."""
        ...

    def exists(self, key: str) -> bool:
        """Return True when ``key`` is present."""
        ...

    def public_url(self, key: str) -> str:
        """Return a client-usable URL for ``key`` (file:// locally, presigned in S3)."""
        ...
