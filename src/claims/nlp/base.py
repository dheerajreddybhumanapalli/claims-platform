from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class SummaryResult:
    summary_text: str
    reviewer_report: str
    model: str


@runtime_checkable
class Summarizer(Protocol):
    def summarize(self, claim) -> SummaryResult:
        """Produce a claim summary and reviewer report."""
        ...
