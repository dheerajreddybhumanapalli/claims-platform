from sqlalchemy import create_engine, select

from claims.db import Base, make_session_factory
from claims.models import Claim, ClaimImage, ClaimSummary, DamageDetection


def _session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return make_session_factory(engine)


def test_claim_roundtrip_with_children():
    Session_ = _session()
    with Session_() as s:
        c = Claim(
            claim_number="CLM-1",
            claimant_name="A",
            policy_number="P-1",
            loss_type="hail",
            incident_date="2026-01-05",
        )
        c.images.append(ClaimImage(storage_key="k1", filename="a.jpg", content_type="image/jpeg"))
        c.detections.append(
            DamageDetection(label="damage", confidence=0.9, severity="severe", bbox={"x1": 0})
        )
        c.summary = ClaimSummary(summary_text="s", reviewer_report="r", model="m")
        s.add(c)
        s.commit()
        cid = c.id

    with Session_() as s:
        got = s.execute(select(Claim).where(Claim.id == cid)).scalar_one()
        assert got.claim_number == "CLM-1"
        assert got.status == "received"
        assert len(got.images) == 1
        assert got.detections[0].severity == "severe"
        assert got.summary is not None
        assert got.summary.model == "m"
