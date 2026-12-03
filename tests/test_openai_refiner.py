from claims.models import Claim, DamageDetection
from claims.nlp.openai_refiner import OpenAIRefiner
from claims.vision.base import Region


def _claim():
    c = Claim(
        claim_number="C1",
        claimant_name="A",
        policy_number="P",
        loss_type="fire",
        incident_date="2026-01-01",
    )
    c.detections = [
        DamageDetection(
            label="d",
            confidence=0.9,
            severity="severe",
            bbox=Region(0, 0, 1, 1).as_dict(),
            model="m",
        )
    ]
    c.images = []
    return c


def test_refiner_falls_back_when_no_key():
    res = OpenAIRefiner(api_key="").summarize(_claim())
    assert "C1" in res.summary_text
    assert res.model == "extractive-v1"


def test_refiner_falls_back_on_network_error(monkeypatch):
    refiner = OpenAIRefiner(api_key="sk-test")

    def boom(*args, **kwargs):
        raise OSError("network down")

    monkeypatch.setattr("urllib.request.urlopen", boom)
    res = refiner.summarize(_claim())
    assert res.model == "extractive-v1"
    assert "C1" in res.summary_text
