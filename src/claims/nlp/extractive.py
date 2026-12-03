"""Deterministic, offline summarizer. No API key, no model download."""

from collections import Counter

from .base import SummaryResult


class ExtractiveSummarizer:
    model = "extractive-v1"

    def summarize(self, claim) -> SummaryResult:
        dets = list(claim.detections)
        counts = Counter(d.severity for d in dets)
        worst = max(counts, key=lambda s: (s != "none", counts[s])) if counts else "none"
        n = len(dets)

        summary = (
            f"Claim {claim.claim_number} for {claim.claimant_name} "
            f"(policy {claim.policy_number}, loss type {claim.loss_type}, "
            f"incident {claim.incident_date}) has {n} detected damage region(s) "
            f"across {len(claim.images)} image(s). Overall severity: {worst}. "
            f"Adjuster notes: {(claim.adjuster_notes or '').strip() or 'none provided'}."
        )

        breakdown = ", ".join(f"{k}={v}" for k, v in sorted(counts.items())) or "none"
        report = (
            f"Reviewer report for {claim.claim_number}\n"
            f"- Regions detected: {n}\n"
            f"- Severity breakdown: {breakdown}\n"
            f"- Overall severity: {worst}\n"
            f"- Suggested action: "
            f"{'escalate to senior adjuster' if worst == 'severe' else 'standard review'}"
        )
        return SummaryResult(summary_text=summary, reviewer_report=report, model=self.model)
