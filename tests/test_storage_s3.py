import boto3
from moto import mock_aws

from claims.storage.s3 import S3BlobStore

# moto validates S3 bucket names (3-63 chars), so "b" is rejected.
BUCKET = "claims-test-bucket"


@mock_aws
def test_s3_roundtrip():
    boto3.client("s3", region_name="us-east-1").create_bucket(Bucket=BUCKET)
    store = S3BlobStore(bucket=BUCKET, region="us-east-1")

    key = store.put("claims/1/a.jpg", b"abc", content_type="image/jpeg")

    assert store.exists(key)
    assert store.get(key) == b"abc"
    url = store.public_url(key)
    assert BUCKET in url  # bucket is in the host
    assert "Signature" in url or "X-Amz" in url  # presigned, not a bare object URL
    assert key in url


@mock_aws
def test_s3_missing_key_is_false():
    boto3.client("s3", region_name="us-east-1").create_bucket(Bucket=BUCKET)
    store = S3BlobStore(bucket=BUCKET, region="us-east-1")
    assert store.exists("nope.jpg") is False


def test_s3_requires_bucket():
    import pytest

    with pytest.raises(ValueError):
        S3BlobStore(bucket="")
