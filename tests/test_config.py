import os

from claims.config import Settings


def test_defaults_are_local_and_offline(monkeypatch):
    for key in list(os.environ):
        if key.startswith("CLAIM_"):
            monkeypatch.delenv(key, raising=False)
    s = Settings()
    assert s.backend == "local"
    assert s.queue_backend == "memory"
    assert s.assessment_backend == "offline"
    assert s.adjudicator_backend == "offline"
    assert s.database_url.startswith("sqlite")
    assert s.mllm_model_id


def test_env_override(monkeypatch):
    monkeypatch.setenv("CLAIM_BACKEND", "aws")
    monkeypatch.setenv("CLAIM_S3_BUCKET", "my-bucket")
    monkeypatch.setenv("CLAIM_ASSESSMENT_BACKEND", "bedrock")
    s = Settings()
    assert s.backend == "aws"
    assert s.s3_bucket == "my-bucket"
    assert s.assessment_backend == "bedrock"


def test_builders_select_offline_by_default():
    from claims.assessment import build_adjudicator, build_assessor
    from claims.assessment.offline import OfflineClaimAdjudicator, OfflineDamageAssessor

    settings = Settings()
    assert isinstance(build_assessor(settings), OfflineDamageAssessor)
    assert isinstance(build_adjudicator(settings), OfflineClaimAdjudicator)
