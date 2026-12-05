"""Deterministic offline adapters: same contracts, no AWS, no network.

These are the default in local mode and the adapters used by CI. They are deliberately
rule-based rather than random so the API, pipeline and tests are reproducible.
"""

from __future__ import annotations

from .base import (
    ClaimDecision,
    DamageAssessment,
    DamagedPart,
    DocumentPayload,
    FraudCode,
    FraudRisk,
    FraudSignal,
    Recommendation,
    Severity,
    highest_fraud_risk,
    money,
)

_SEVERITY_BY_LOSS = {
    "hail": Severity.moderate,
    "wind": Severity.minor,
    "fire": Severity.severe,
    "water": Severity.moderate,
    "theft": Severity.minor,
    "collision": Severity.moderate,
}

_PARTS_BY_LOSS = {
    "hail": (("roof", "hail impact"), ("gutters", "denting"), ("skylight", "cracked glazing")),
    "wind": (("roof", "lifted shingles"), ("siding", "wind damage"), ("fence", "blown down")),
    "fire": (
        ("roof structure", "fire damage"),
        ("kitchen", "smoke damage"),
        ("electrical", "fire damage"),
    ),
    "water": (
        ("flooring", "water damage"),
        ("drywall", "water staining"),
        ("ceiling", "water damage"),
    ),
    "theft": (("entry door", "forced entry"), ("window", "broken glazing")),
    "collision": (
        ("front bumper", "impact damage"),
        ("fender", "impact damage"),
        ("windshield", "cracked glass"),
    ),
}

_COST_BANDS = {
    Severity.minor: (180.0, 650.0),
    Severity.moderate: (650.0, 3200.0),
    Severity.severe: (3200.0, 14000.0),
}

_UNDERSTATE_PHRASES = ("no damage", "undamaged", "nothing wrong", "cosmetic only")


class OfflineDamageAssessor:
    """Deterministic stage-1 stand-in for the Bedrock MLLM."""

    model = "offline-mllm-v1"

    def assess(self, claim, documents: list[DocumentPayload]) -> DamageAssessment:
        severity = _SEVERITY_BY_LOSS.get(claim.loss_type, Severity.moderate)
        if not documents:
            return DamageAssessment(
                damaged_parts=[],
                confidence=0.35,
                evidence="No photos or documents were submitted, so nothing could be verified.",
            )

        parts = _PARTS_BY_LOSS.get(claim.loss_type, (("property", "damage"),))
        damaged: list[DamagedPart] = []
        for index, (part, damage_type) in enumerate(parts):
            part_severity = severity if index == 0 else _one_step_down(severity)
            low, high = _COST_BANDS[part_severity]
            damaged.append(
                DamagedPart(
                    part=part,
                    damage_type=damage_type,
                    severity=part_severity,
                    confidence=round(max(0.55, 0.92 - 0.04 * index), 2),
                    description=f"Visible {damage_type} consistent with a {claim.loss_type} loss.",
                    repair_cost_low=low,
                    repair_cost_high=high,
                )
            )

        return DamageAssessment(
            damaged_parts=damaged,
            confidence=0.88,
            evidence=(
                f"Reviewed {len(documents)} submitted document(s) for a "
                f"{claim.loss_type} loss; findings are consistent across views."
            ),
        )


class OfflineClaimAdjudicator:
    """Deterministic stage-2 stand-in for the Bedrock LLM.

    It applies the fraud cross-check rules that the production prompt asks the model
    for, which keeps the routing behaviour testable without a model call.
    """

    model = "offline-llm-v1"

    def adjudicate(self, claim, assessment: DamageAssessment) -> ClaimDecision:
        notes = (claim.adjuster_notes or "").strip()
        lowered = notes.lower()
        signals: list[FraudSignal] = []

        if not notes:
            signals.append(
                FraudSignal(
                    code=FraudCode.missing_adjuster_notes,
                    risk=FraudRisk.low,
                    detail="No adjuster notes were supplied to cross-check the evidence.",
                )
            )
        elif any(
            phrase in lowered for phrase in _UNDERSTATE_PHRASES
        ) and assessment.overall_severity in {
            Severity.moderate,
            Severity.severe,
        }:
            signals.append(
                FraudSignal(
                    code=FraudCode.notes_understate_damage,
                    risk=FraudRisk.high,
                    detail=(
                        f"Notes describe little or no damage, but the evidence shows "
                        f"{assessment.overall_severity.value} damage."
                    ),
                )
            )

        if "prior claim" in lowered or "previous claim" in lowered:
            signals.append(
                FraudSignal(
                    code=FraudCode.prior_claim_language,
                    risk=FraudRisk.medium,
                    detail="Adjuster notes reference an earlier claim; check for duplicate submission.",
                )
            )

        if not assessment.damaged_parts:
            signals.append(
                FraudSignal(
                    code=FraudCode.no_evidence,
                    risk=FraudRisk.medium,
                    detail="No damaged parts were identified in the submitted evidence.",
                )
            )

        fraud_risk = highest_fraud_risk(signals)
        confidence = 0.92 if notes else 0.70
        if fraud_risk is FraudRisk.high:
            recommendation = Recommendation.escalate
        elif fraud_risk is FraudRisk.medium or confidence < 0.75:
            recommendation = Recommendation.review
        else:
            recommendation = Recommendation.approve

        parts = (
            ", ".join(f"{part.part} ({part.severity.value})" for part in assessment.damaged_parts)
            or "no damaged parts"
        )
        summary = (
            f"Claim {claim.claim_number} for {claim.claimant_name} "
            f"(policy {claim.policy_number}, {claim.loss_type} loss on {claim.incident_date}) "
            f"assessed {len(assessment.damaged_parts)} damaged part(s): {parts}. "
            f"Estimated repair cost {money(assessment.total_repair_cost_low)}-"
            f"{money(assessment.total_repair_cost_high)}. "
            f"Fraud risk: {fraud_risk.value}. Recommendation: {recommendation.value}. "
            f"Adjuster notes: {notes or 'none provided'}."
        )

        signal_lines = (
            "\n".join(
                f"- [{signal.risk.value}] {signal.code.value}: {signal.detail}"
                for signal in signals
            )
            or "- No fraud indicators found."
        )
        report = (
            f"Reviewer report for {claim.claim_number}\n"
            f"- Evidence reviewed: {len(claim.images)} document(s)\n"
            f"- Assessment confidence: {assessment.confidence:.2f}\n"
            f"- Decision confidence: {confidence:.2f}\n"
            f"- Overall severity: {assessment.overall_severity.value}\n"
            f"- Repair estimate: {money(assessment.total_repair_cost_low)}-"
            f"{money(assessment.total_repair_cost_high)}\n"
            f"- Fraud signals:\n{signal_lines}\n"
            f"- Suggested action: {recommendation.value}"
        )

        return ClaimDecision(
            summary=summary,
            reviewer_report=report,
            fraud_signals=signals,
            fraud_risk=fraud_risk,
            recommendation=recommendation,
            confidence=confidence,
        )


def _one_step_down(severity: Severity) -> Severity:
    order = [Severity.none, Severity.minor, Severity.moderate, Severity.severe]
    return order[max(0, order.index(severity) - 1)]
