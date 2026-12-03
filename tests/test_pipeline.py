from sqlalchemy import create_engine, select

from claims.db import Base, make_session_factory
from claims.models import Claim, ClaimImage, ProcessingJob
from claims.nlp.extractive import ExtractiveSummarizer
from claims.pipeline.local import LocalWorkflow
from claims.queue.memory import InMemoryQueue
from claims.storage.local import LocalBlobStore
from claims.vision.mock import MockDetector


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
        detector=MockDetector(),
        summarizer=ExtractiveSummarizer(),
        queue=queue,
    )
    return factory, store, wf


def _new_claim(factory, number="CLM-100"):
    with factory() as s:
        c = Claim(
            claim_number=number,
            claimant_name="A",
            policy_number="P",
            loss_type="hail",
            incident_date="2026-03-03",
        )
        s.add(c)
        s.commit()
        return c.id


def _jpg_bytes():
    from io import BytesIO

    from PIL import Image

    buf = BytesIO()
    Image.new("RGB", (640, 480), "white").save(buf, format="JPEG")
    return buf.getvalue()


def _add_image(factory, claim_id, key):
    """Create the ClaimImage row that points at bytes already in the store."""
    with factory() as s:
        s.add(
            ClaimImage(
                claim_id=claim_id,
                storage_key=key,
                filename=key.rsplit("/", 1)[-1],
                content_type="image/jpeg",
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
        assert len(got.detections) == 4  # MockDetector -> 4 tiles at 640x480
        assert got.summary is not None
        assert "CLM-100" in got.summary.summary_text
        assert got.risk_score == 0.5  # worst of {moderate, minor}
        job = s.execute(select(ProcessingJob).where(ProcessingJob.claim_id == cid)).scalar_one()
        assert job.state == "succeeded"
        assert job.error == ""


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
        assert job.error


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
