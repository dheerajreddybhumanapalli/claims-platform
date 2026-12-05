"""LLM evaluation harness entry point.

Scores the assessment stage on labelled example claims with the offline
adapter, so the metric pipeline itself is testable without AWS.

Run: uv run python scripts/run_evals.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from claims.assessment.base import DocumentPayload, Severity  # noqa: E402
from claims.assessment.evals import EvalCase, evaluate  # noqa: E402
from claims.assessment.offline import OfflineDamageAssessor  # noqa: E402
from claims.models import Claim  # noqa: E402


def _claim(number: str, loss_type: str) -> Claim:
    return Claim(
        claim_number=number,
        claimant_name="Eval",
        policy_number="P-EVAL",
        loss_type=loss_type,
        incident_date="2026-05-01",
        adjuster_notes="Evaluator note.",
    )


def _cases() -> list[EvalCase]:
    return [
        EvalCase(
            name="hail-roof",
            claim=_claim("CLM-EVAL-1", "hail"),
            documents=(DocumentPayload("roof.jpg", "image/jpeg", b"jpeg"),),
            expected_severity=Severity.moderate,
            expected_parts=("roof", "gutters", "skylight"),
            expected_cost_mid=2600,
        ),
        EvalCase(
            name="fire-kitchen",
            claim=_claim("CLM-EVAL-2", "fire"),
            documents=(DocumentPayload("kitchen.jpg", "image/jpeg", b"jpeg"),),
            expected_severity=Severity.severe,
            expected_parts=("roof structure", "kitchen", "electrical"),
            expected_cost_mid=12500,
        ),
    ]


def main() -> None:
    report = evaluate(OfflineDamageAssessor(), _cases())
    print(json.dumps(report.as_dict(), indent=2))
    if report.schema_valid_rate < 1.0:
        raise SystemExit("eval failed: every case must produce valid structured output")


if __name__ == "__main__":
    main()
