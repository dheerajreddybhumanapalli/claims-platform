import pytest
from PIL import Image

from claims.vision.clip_scorer import ClipSeverityScorer

pytestmark = pytest.mark.slow


def test_clip_returns_known_severity():
    scorer = ClipSeverityScorer()  # downloads ~600MB once into data/hf
    img = Image.new("RGB", (224, 224), "grey")
    severity, confidence = scorer.score(img)
    assert severity in {"none", "minor", "moderate", "severe"}
    assert 0.0 <= confidence <= 1.0


def test_clip_is_deterministic():
    scorer = ClipSeverityScorer()
    img = Image.new("RGB", (224, 224), "grey")
    assert scorer.score(img) == scorer.score(img)
