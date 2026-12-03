"""Claim summarisation ports and adapters."""

from .base import SummaryResult
from .extractive import ExtractiveSummarizer


def build_summarizer(settings):
    """Pick the adapter named by ``settings.summary_backend``."""
    if settings.summary_backend == "openai":
        from .openai_refiner import OpenAIRefiner

        return OpenAIRefiner(api_key=settings.openai_api_key)
    return ExtractiveSummarizer()


__all__ = ["SummaryResult", "ExtractiveSummarizer", "build_summarizer"]
