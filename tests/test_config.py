import os

from claims.config import Settings


def test_defaults_are_local(monkeypatch):
    for key in list(os.environ):
        if key.startswith("CLAIM_"):
            monkeypatch.delenv(key, raising=False)
    s = Settings()
    assert s.backend == "local"
    assert s.queue_backend == "memory"
    assert s.summary_backend == "extractive"
    assert s.database_url.startswith("sqlite")


def test_env_override(monkeypatch):
    monkeypatch.setenv("CLAIM_BACKEND", "aws")
    monkeypatch.setenv("CLAIM_S3_BUCKET", "my-bucket")
    s = Settings()
    assert s.backend == "aws"
    assert s.s3_bucket == "my-bucket"
