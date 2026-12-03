import pytest

from claims.storage.local import LocalBlobStore


def test_put_get_exists(tmp_path):
    store = LocalBlobStore(root=tmp_path)
    key = store.put("claims/1/a.jpg", b"\x00\x01", content_type="image/jpeg")
    assert store.exists(key)
    assert store.get(key) == b"\x00\x01"
    assert store.public_url(key).endswith("a.jpg")


def test_path_traversal_blocked(tmp_path):
    store = LocalBlobStore(root=tmp_path)
    with pytest.raises(ValueError):
        store.put("../escape.jpg", b"x")


def test_build_blob_store_selects_local(tmp_path, monkeypatch):
    from claims.config import Settings
    from claims.storage import build_blob_store

    store = build_blob_store(Settings(upload_dir=str(tmp_path)))
    assert isinstance(store, LocalBlobStore)
