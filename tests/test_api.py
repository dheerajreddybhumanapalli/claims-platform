import io
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine

from claims.api.main import create_app
from claims.assessment.offline import OfflineClaimAdjudicator, OfflineDamageAssessor
from claims.db import Base, make_session_factory
from claims.pipeline.local import LocalWorkflow
from claims.queue.memory import InMemoryQueue
from claims.storage.local import LocalBlobStore


@pytest.fixture
def client(tmp_path):
    # File-backed SQLite (not in-memory + StaticPool): each thread opens its own
    # connection, so the request thread and the worker thread cannot race on a
    # single shared connection and read a pre-commit snapshot.
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    store = LocalBlobStore(root=tmp_path)
    queue = InMemoryQueue()
    wf = LocalWorkflow(
        session_factory=factory,
        store=store,
        assessor=OfflineDamageAssessor(),
        adjudicator=OfflineClaimAdjudicator(),
        queue=queue,
    )
    app = create_app(session_factory=factory, store=store, workflow=wf, queue=queue)
    with TestClient(app) as c:
        yield c
    wf.stop()


def _jpg():
    buf = io.BytesIO()
    Image.new("RGB", (640, 480), "white").save(buf, format="JPEG")
    buf.seek(0)
    return buf


def _payload(number="CLM-200"):
    return {
        "claim_number": number,
        "claimant_name": "A",
        "policy_number": "P",
        "loss_type": "hail",
        "incident_date": "2026-04-04",
        "adjuster_notes": "Hail hits across the roof and gutters.",
    }


def test_health(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_openapi_served(client):
    r = client.get("/openapi.json")
    assert r.status_code == 200
    assert "/claims" in r.json()["paths"]


def test_create_claim_with_image(client):
    r = client.post(
        "/claims",
        data=_payload("CLM-200"),
        files={"images": ("a.jpg", _jpg(), "image/jpeg")},
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["claim_number"] == "CLM-200"
    assert body["status"] == "received"
    assert body["fraud_risk"] is None
    assert len(body["images"]) == 1


def test_create_claim_with_pdf(client):
    r = client.post(
        "/claims",
        data=_payload("CLM-207"),
        files={"images": ("report.pdf", io.BytesIO(b"%PDF-1.7 fake"), "application/pdf")},
    )
    assert r.status_code == 201, r.text
    assert r.json()["images"][0]["content_type"] == "application/pdf"


def test_create_claim_without_image(client):
    r = client.post("/claims", data=_payload("CLM-204"))
    assert r.status_code == 201
    assert r.json()["images"] == []


def test_duplicate_claim_number_rejected(client):
    data = _payload("CLM-203")
    first = client.post("/claims", data=data, files={"images": ("a.jpg", _jpg(), "image/jpeg")})
    assert first.status_code == 201
    second = client.post("/claims", data=data, files={"images": ("a.jpg", _jpg(), "image/jpeg")})
    assert second.status_code == 409


def test_process_then_read(client):
    cid = client.post(
        "/claims",
        data=_payload("CLM-201"),
        files={"images": ("a.jpg", _jpg(), "image/jpeg")},
    ).json()["id"]

    r = client.post(f"/claims/{cid}/process")
    assert r.status_code == 202
    assert r.json()["accepted"] is True

    detail = {}
    for _ in range(60):
        detail = client.get(f"/claims/{cid}").json()
        if detail["status"] in {"assessed", "failed", "needs_review"}:
            break
        time.sleep(0.05)

    assert detail["status"] == "assessed"
    assert len(detail["findings"]) == 3
    assert detail["findings"][0]["part"] == "roof"
    assert detail["findings"][0]["repair_cost_high"] > 0
    assert detail["summary"]["summary_text"].startswith("Claim CLM-201")
    assert detail["summary"]["recommendation"] == "approve"
    assert detail["fraud_risk"] == "low"
    assert detail["risk_score"] == 0.5
    assert detail["estimated_cost_low"] == 1010.0
    assert detail["assessment_confidence"] == 0.88


def test_status_endpoint_reports_job(client):
    cid = client.post(
        "/claims",
        data=_payload("CLM-205"),
        files={"images": ("a.jpg", _jpg(), "image/jpeg")},
    ).json()["id"]
    client.post(f"/claims/{cid}/process")

    body = {}
    for _ in range(60):
        body = client.get(f"/claims/{cid}/status").json()
        if body["status"] in {"assessed", "failed", "needs_review"}:
            break
        time.sleep(0.05)

    assert body["status"] == "assessed"
    assert body["job"]["state"] == "succeeded"


def test_list_claims(client):
    client.post(
        "/claims",
        data=_payload("CLM-202"),
        files={"images": ("a.jpg", _jpg(), "image/jpeg")},
    )
    r = client.get("/claims")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] >= 1
    assert any(c["claim_number"] == "CLM-202" for c in body["items"])


def test_get_missing_claim_404(client):
    assert client.get("/claims/nope").status_code == 404
    assert client.post("/claims/nope/process").status_code == 404
    assert client.get("/claims/nope/status").status_code == 404


def test_review_approved_by_adjuster(client):
    data = _payload("CLM-210")
    data["adjuster_notes"] = ""
    cid = client.post(
        "/claims",
        data=data,
        files={"images": ("a.jpg", _jpg(), "image/jpeg")},
    ).json()["id"]
    client.post(f"/claims/{cid}/process")
    for _ in range(60):
        if client.get(f"/claims/{cid}").json()["status"] == "needs_review":
            break
        time.sleep(0.05)

    r = client.post(
        f"/claims/{cid}/review",
        json={"decision": "approve", "reviewer": "Dana", "notes": "Photos match."},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "approved"
    assert body["reviewed_by"] == "Dana"
    assert body["review_notes"] == "Photos match."
    assert body["reviewed_at"]


def test_review_requires_known_decision(client):
    cid = client.post("/claims", data=_payload("CLM-211")).json()["id"]
    r = client.post(
        f"/claims/{cid}/review",
        json={"decision": "maybe", "reviewer": "Dana"},
    )
    assert r.status_code == 422


def test_review_missing_claim_404(client):
    r = client.post(
        "/claims/nope/review",
        json={"decision": "approve", "reviewer": "Dana"},
    )
    assert r.status_code == 404


def test_review_twice_conflicts(client):
    cid = client.post(
        "/claims",
        data=_payload("CLM-212"),
        files={"images": ("a.jpg", _jpg(), "image/jpeg")},
    ).json()["id"]
    client.post(f"/claims/{cid}/process")
    for _ in range(60):
        if client.get(f"/claims/{cid}").json()["status"] == "assessed":
            break
        time.sleep(0.05)

    first = client.post(
        f"/claims/{cid}/review",
        json={"decision": "deny", "reviewer": "Dana"},
    )
    assert first.status_code == 200
    second = client.post(
        f"/claims/{cid}/review",
        json={"decision": "approve", "reviewer": "Dana"},
    )
    assert second.status_code == 409


def test_list_filter_by_status(client):
    client.post("/claims", data=_payload("CLM-213"))
    r = client.get("/claims", params={"status": "needs_review"})
    assert r.status_code == 200
    assert all(item["status"] == "needs_review" for item in r.json()["items"])


def test_index_page_renders(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "Claims Platform" in r.text


def test_claim_image_served(client):
    cid = client.post(
        "/claims",
        data=_payload("CLM-206"),
        files={"images": ("a.jpg", _jpg(), "image/jpeg")},
    ).json()["id"]
    image_id = client.get(f"/claims/{cid}").json()["images"][0]["id"]

    r = client.get(f"/claims/{cid}/images/{image_id}")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("image/")
    assert len(r.content) > 100
