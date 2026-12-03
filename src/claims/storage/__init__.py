"""Blob storage port.

The interface every adapter implements. ``LocalBlobStore`` writes to disk;
``S3BlobStore`` writes to S3 with the identical key layout, so a claim's
``storage_key`` is portable between environments.
"""

from .base import BlobStore
from .local import LocalBlobStore, build_blob_store

__all__ = ["BlobStore", "LocalBlobStore", "build_blob_store"]
