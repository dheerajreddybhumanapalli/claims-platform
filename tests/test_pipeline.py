from io import BytesIO

from PIL import Image
from sqlalchemy import create_engine, select

from claims.assessment.offline import OfflineClaimAdjudicator, OfflineDamageAssessor
from claims.db import Base, make_session_factory
from claims.models import Claim, ClaimImage, ProcessingJob
from claims.pipeline.local import LocalWorkflow
from claims.queue.memory import InMemoryQueue
from claims.storage.local import LocalBlobStore


def _wire(tmp_path):
    # File-backed SQLite (not in-memory + StaticPool): the worker thread opens its
    # own connection instead of sharing one with the caller, so it cannot read a
    # stale pre-commit snapshot of the claim's images.
    engine = create_engine(
        f"sqlite:///{tmp_path / 'pipeline.db'}",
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
    return factory, store, wf


def _new_claim(factory, number="CLM-100", notes="Hail hits across the roof and gutters."):
    with factory() as s:
        c = Claim(
            claim_number=number,
            claimant_name="A",
            policy_number="P",
            loss_type="hail",
            incident_date="2026-03-03",
            adjuster_notes=notes,
        )
        s.add(c)
        s.commit()
        return c.id


def _jpg_bytes():
    buf = BytesIO()
    Image.new("RGB", (640, 480), "white").save(buf, format="JPEG")
    return buf.getvalue()


def _add_image(factory, claim_id, key, content_type="image/jpeg"):
    """Create the ClaimImage row that points at bytes already in the store."""
    with factory() as s:
        s.add(
            ClaimImage(
                claim_id=claim_id,
                storage_key=key,
                filename=key.rsplit("/", 1)[-1],
                content_type=content_type,
            )
        )
        s.commit()


def test_full_pipeline_happy_path(tmp_path):
    factory, store, wf = _wire(tmp_path)
    cid = _new_claim(factory)
    key = store.put(f"claims/{cid}/0.jpg", _jpg_bytes(), content_type="image/jpeg")
    _add_image(factory, cid, key)

    wf.run_claim(cid)

    with factory() as s:
        got = s.get(Claim, cid)
        assert got.status == "assessed"
        assert len(got.findings) == 3
        assert {finding.part for finding in got.findings} == {"roof", "gutters", "skylight"}
        assert got.summary is not None
        assert "CLM-100" in got.summary.summary_text
        assert got.summary.recommendation == "approve"
        assert got.summary.fraud_risk == "low"
        assert got.risk_score == 0.5
        assert got.estimated_cost_low == 1010.0
        assert got.estimated_cost_high == 4500.0
        assert got.assessment_confidence == 0.88
        job = s.execute(select(ProcessingJob).where(ProcessingJob.claim_id == cid)).scalar_one()
        assert job.state == "succeeded"
        assert job.error == ""


def test_pipeline_accepts_pdf_evidence(tmp_path):
    factory, store, wf = _wire(tmp_path)
    cid = _new_claim(factory, "CLM-103")
    key = store.put(f"claims/{cid}/0.pdf", b"%PDF-1.7\nfake report\n")
    _add_image(factory, cid, key, content_type="application/pdf")

    wf.run_claim(cid)

    with factory() as s:
        got = s.get(Claim, cid)
        assert got.status == "assessed"
        assert len(got.findings) == 3


def test_pipeline_routes_empty_evidence_to_review(tmp_path):
    factory, store, wf = _wire(tmp_path)
    cid = _new_claim(factory, "CLM-104", notes="")
    # No documents attached: the assessor cannot verify anything.
    wf.run_claim(cid)

    with factory() as s:
        got = s.get(Claim, cid)
        assert got.status == "needs_review"
        assert got.findings == []
        assert got.summary.recommendation == "review"
        assert got.summary.fraud_risk == "medium"


def test_pipeline_routes_high_fraud_risk_to_review(tmp_path):
    factory, store, wf = _wire(tmp_path)
    cid = _new_claim(factory, "CLM-107", notes="No damage found, cosmetic only.")
    key = store.put(f"claims/{cid}/0.jpg", _jpg_bytes(), content_type="image/jpeg")
    _add_image(factory, cid, key)

    wf.run_claim(cid)

    with factory() as s:
        got = s.get(Claim, cid)
        assert got.status == "needs_review"
        assert got.summary.recommendation == "escalate"
        assert got.fraud_risk == "high"


def test_pipeline_routes_low_confidence_decision_to_review(tmp_path):
    factory, store, wf = _wire(tmp_path)
    cid = _new_claim(factory, "CLM-108", notes="")
    key = store.put(f"claims/{cid}/0.jpg", _jpg_bytes(), content_type="image/jpeg")
    _add_image(factory, cid, key)

    wf.run_claim(cid)

    with factory() as s:
        got = s.get(Claim, cid)
        # Missing adjuster notes drop decision confidence below the threshold.
        assert got.status == "needs_review"
        assert got.summary.confidence < 0.75


def test_pipeline_marks_failed_on_bad_image(tmp_path):
    factory, store, wf = _wire(tmp_path)
    cid = _new_claim(factory, "CLM-101")
    key = store.put(f"claims/{cid}/0.jpg", b"not-an-image")
    _add_image(factory, cid, key)

    wf.run_claim(cid)

    with factory() as s:
        got = s.get(Claim, cid)
        assert got.status == "failed"
        job = s.execute(select(ProcessingJob).where(ProcessingJob.claim_id == cid)).scalar_one()
        assert job.state == "failed"
        assert "unreadable image" in job.error


def test_pipeline_marks_failed_on_unsupported_evidence(tmp_path):
    factory, store, wf = _wire(tmp_path)
    cid = _new_claim(factory, "CLM-105")
    key = store.put(f"claims/{cid}/0.txt", b"notes")
    _add_image(factory, cid, key, content_type="text/plain")

    wf.run_claim(cid)

    with factory() as s:
        got = s.get(Claim, cid)
        assert got.status == "failed"
        job = s.execute(select(ProcessingJob).where(ProcessingJob.claim_id == cid)).scalar_one()
        assert "unsupported evidence type" in job.error


def test_rerun_replaces_findings_instead_of_duplicating(tmp_path):
    factory, store, wf = _wire(tmp_path)
    cid = _new_claim(factory, "CLM-106")
    key = store.put(f"claims/{cid}/0.jpg", _jpg_bytes(), content_type="image/jpeg")
    _add_image(factory, cid, key)

    wf.run_claim(cid)
    wf.run_claim(cid)

    with factory() as s:
        assert len(s.get(Claim, cid).findings) == 3


def test_start_publishes_to_queue(tmp_path):
    factory, store, wf = _wire(tmp_path)
    cid = _new_claim(factory, "CLM-102")
    key = store.put(f"claims/{cid}/0.jpg", _jpg_bytes(), content_type="image/jpeg")
    _add_image(factory, cid, key)

    execution = wf.start(cid)
    assert execution == f"local-{cid}"

    wf._stop.wait(1.0)  # let the worker drain
    with factory() as s:
        assert s.get(Claim, cid).status == "assessed"
    wf.stop()


def test_unknown_claim_is_noop(tmp_path):
    factory, store, wf = _wire(tmp_path)
    wf.run_claim("does-not-exist")  # must not raise
