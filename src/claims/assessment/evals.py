"""Offline evaluation harness for the assessment contract.

The harness scores any :class:`DamageAssessor` implementation (offline or Bedrock)
against a small labelled case set. It measures the things a claims reviewer actually
cares about: did the model produce valid structured output, did it get the overall
severity right, did it find the expected parts, and how far off was the repair estimate.

``scripts/run_evals.py`` runs it against the offline adapter so the report is reproducible
in CI; point it at the Bedrock adapters with real credentials to evaluate a live model.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .base import DamageAssessment, DamageAssessor, DocumentPayload, Severity


@dataclass(frozen=True)
class EvalCase:
    """One labelled claim plus the evidence that would be submitted with it."""

    name: str
    claim: Any
    documents: tuple[DocumentPayload, ...]
    expected_severity: Severity
    expected_parts: tuple[str, ...]
    expected_cost_mid: float


@dataclass(frozen=True)
class EvalReport:
    cases: int
    schema_valid_rate: float
    severity_accuracy: float
    mean_part_recall: float
    mean_cost_error_pct: float

    def as_dict(self) -> dict:
        return {
            "cases": self.cases,
            "schema_valid_rate": round(self.schema_valid_rate, 4),
            "severity_accuracy": round(self.severity_accuracy, 4),
            "mean_part_recall": round(self.mean_part_recall, 4),
            "mean_cost_error_pct": round(self.mean_cost_error_pct, 4),
        }


def evaluate(assessor: DamageAssessor, cases: list[EvalCase]) -> EvalReport:
    """Run ``assessor`` over ``cases`` and aggregate the metrics."""
    if not cases:
        raise ValueError("evaluate() needs at least one case")

    valid = 0
    severity_hits = 0
    recalls: list[float] = []
    cost_errors: list[float] = []

    for case in cases:
        try:
            assessment = assessor.assess(case.claim, list(case.documents))
        except Exception:  # noqa: BLE001 - an invalid model output counts against validity
            continue

        valid += 1
        if assessment.overall_severity is case.expected_severity:
            severity_hits += 1
        recalls.append(_part_recall(assessment, case.expected_parts))
        cost_errors.append(_cost_error(assessment, case.expected_cost_mid))

    total = len(cases)
    return EvalReport(
        cases=total,
        schema_valid_rate=valid / total,
        severity_accuracy=severity_hits / total,
        mean_part_recall=sum(recalls) / len(recalls) if recalls else 0.0,
        mean_cost_error_pct=sum(cost_errors) / len(cost_errors) if cost_errors else 1.0,
    )


def _part_recall(assessment: DamageAssessment, expected: tuple[str, ...]) -> float:
    if not expected:
        return 1.0
    found = {part.part for part in assessment.damaged_parts}
    return len(found.intersection(expected)) / len(expected)


def _cost_error(assessment: DamageAssessment, expected_mid: float) -> float:
    if expected_mid <= 0:
        return 0.0
    predicted_mid = (assessment.total_repair_cost_low + assessment.total_repair_cost_high) / 2
    return abs(predicted_mid - expected_mid) / expected_mid
