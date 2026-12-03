from claims.models import Claim, DamageDetection
from claims.nlp.extractive import ExtractiveSummarizer
from claims.vision.base import Region


def _claim():
    c = Claim(
        claim_number="CLM-9",
        claimant_name="Jane",
        policy_number="P-9",
        loss_type="hail",
        incident_date="2026-02-01",
        adjuster_notes="Roof hail hits, two windows cracked.",
    )
    c.detections = [
        DamageDetection(
            label="damage",
            confidence=0.8,
            severity="severe",
            bbox=Region(0, 0, 5, 5).as_dict(),
            model="m",
        ),
        DamageDetection(
            label="damage",
            confidence=0.5,
            severity="minor",
            bbox=Region(0, 0, 5, 5).as_dict(),
            model="m",
        ),
    ]
    c.images = []
    return c


def test_summary_mentions_claim_and_severity():
    res = ExtractiveSummarizer().summarize(_claim())
    assert "CLM-9" in res.summary_text
    assert "severe" in res.summary_text
    assert "2" in res.summary_text


def test_reviewer_report_lists_counts():
    res = ExtractiveSummarizer().summarize(_claim())
    assert "severe" in res.reviewer_report
    assert "minor" in res.reviewer_report
    assert "escalate to senior adjuster" in res.reviewer_report


def test_summary_is_deterministic():
    a = ExtractiveSummarizer().summarize(_claim())
    b = ExtractiveSummarizer().summarize(_claim())
    assert a == b


def test_build_summarizer_default():
    from claims.config import Settings
    from claims.nlp import build_summarizer

    assert isinstance(build_summarizer(Settings()), ExtractiveSummarizer)


def test_build_summarizer_openai_without_key_falls_back():
    from claims.config import Settings
    from claims.nlp import build_summarizer
    from claims.nlp.openai_refiner import OpenAIRefiner

    s = build_summarizer(Settings(summary_backend="openai", openai_api_key=""))
    assert isinstance(s, OpenAIRefiner)
    assert "CLM-9" in s.summarize(_claim()).summary_text
