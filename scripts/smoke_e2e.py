"""End-to-end smoke test with the offline adapters: create a claim, run the
pipeline, print the structured assessment as JSON.

Run: uv run python scripts/smoke_e2e.py
No AWS credentials, model downloads or network access are required.
"""

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PIL import Image  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402

from claims.assessment.offline import (  # noqa: E402
    OfflineClaimAdjudicator,
    OfflineDamageAssessor,
)
from claims.db import Base, make_session_factory  # noqa: E402
from claims.models import Claim, ClaimImage  # noqa: E402
from claims.pipeline.local import LocalWorkflow  # noqa: E402
from claims.queue.memory import InMemoryQueue  # noqa: E402
from claims.storage.local import LocalBlobStore  # noqa: E402


def _jpg_bytes() -> bytes:
    from io import BytesIO

    buf = BytesIO()
    Image.new("RGB", (640, 480), "white").save(buf, format="JPEG")
    return buf.getvalue()


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        engine = create_engine(
            f"sqlite:///{tmp / 'smoke.db'}", connect_args={"check_same_thread": False}
        )
        Base.metadata.create_all(engine)
        factory = make_session_factory(engine)
        store = LocalBlobStore(root=tmp)
        wf = LocalWorkflow(
            session_factory=factory,
            store=store,
            assessor=OfflineDamageAssessor(),
            adjudicator=OfflineClaimAdjudicator(),
            queue=InMemoryQueue(),
        )

        with factory() as s:
            claim = Claim(
                claim_number="CLM-SMOKE",
                claimant_name="Smoke Test",
                policy_number="P-SMOKE",
                loss_type="hail",
                incident_date="2026-05-01",
                adjuster_notes="Hail hits across the roof and gutters.",
            )
            s.add(claim)
            s.commit()
            claim_id = claim.id
            key = store.put(f"claims/{claim_id}/0.jpg", _jpg_bytes(), content_type="image/jpeg")
            s.add(
                ClaimImage(
                    claim_id=claim_id,
                    storage_key=key,
                    filename="0.jpg",
                    content_type="image/jpeg",
                )
            )
            s.commit()

        wf.run_claim(claim_id)

        with factory() as s:
            got = s.get(Claim, claim_id)
            payload = {
                "claim_id": claim_id,
                "status": got.status,
                "findings": [
                    {
                        "part": f.part,
                        "severity": f.severity,
                        "confidence": f.confidence,
                        "repair_cost_low": f.repair_cost_low,
                        "repair_cost_high": f.repair_cost_high,
                    }
                    for f in got.findings
                ],
                "overall_severity": (got.findings[0].severity if got.findings else "none"),
                "assessment_confidence": got.assessment_confidence,
                "estimated_cost_low": got.estimated_cost_low,
                "estimated_cost_high": got.estimated_cost_high,
                "fraud_risk": got.fraud_risk,
                "summary": got.summary.summary_text if got.summary else "",
                "recommendation": (got.summary.recommendation if got.summary else ""),
            }

    print(json.dumps(payload))
    if payload["status"] == "failed":
        raise SystemExit("smoke test failed: claim did not reach a completed state")


if __name__ == "__main__":
    main()
