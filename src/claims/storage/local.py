"""Filesystem-backed blob store — the local default."""

from pathlib import Path

from .base import BlobStore


class LocalBlobStore:
    """Stores objects under a root directory, mirroring the S3 key layout 1:1."""

    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if not str(p).startswith(str(self.root)):
            raise ValueError(f"key escapes root: {key!r}")
        return p

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return key

    def get(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def public_url(self, key: str) -> str:
        return self._path(key).as_uri()


def build_blob_store(settings) -> BlobStore:
    """Pick the adapter named by ``settings.backend``."""
    if settings.backend == "aws":
        from .s3 import S3BlobStore

        return S3BlobStore(bucket=settings.s3_bucket, region=settings.aws_region)
    return LocalBlobStore(root=settings.upload_dir)
