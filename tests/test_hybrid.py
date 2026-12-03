from PIL import Image

from claims.vision.base import Detection, Region, overall_severity
from claims.vision.hybrid import HybridDetector


class FixedProposer:
    def propose(self, image):
        return [Region(0, 0, 10, 10), Region(10, 0, 20, 10)]


class FixedScorer:
    def score(self, crop):
        return ("severe", 0.8) if crop.size == (10, 10) else ("minor", 0.4)


def test_hybrid_combines_proposals_and_scoring():
    dets = HybridDetector(FixedProposer(), FixedScorer()).detect(
        Image.new("RGB", (20, 10), "white")
    )
    assert len(dets) == 2
    assert all(isinstance(d, Detection) for d in dets)
    assert dets[0].severity == "severe"
    assert dets[0].bbox.area == 100
    assert dets[1].bbox.area == 100


def test_hybrid_skips_tiny_crops():
    class TinyProposer:
        def propose(self, image):
            return [Region(0, 0, 4, 4)]

    dets = HybridDetector(TinyProposer(), FixedScorer()).detect(Image.new("RGB", (20, 20), "white"))
    assert dets == []


def test_hybrid_respects_min_confidence():
    class MixedProposer:
        """One 10x10 region (conf 0.8) and one 20x10 region (conf 0.4)."""

        def propose(self, image):
            return [Region(0, 0, 10, 10), Region(10, 0, 30, 10)]

    dets = HybridDetector(MixedProposer(), FixedScorer(), min_confidence=0.5).detect(
        Image.new("RGB", (30, 10), "white")
    )
    assert len(dets) == 1
    assert dets[0].severity == "severe"
    assert dets[0].confidence == 0.8


def test_overall_severity_is_max():
    dets = [
        Detection("damage", 0.9, "minor", Region(0, 0, 1, 1), "m"),
        Detection("damage", 0.9, "severe", Region(0, 0, 1, 1), "m"),
    ]
    assert overall_severity(dets) == "severe"


def test_overall_severity_empty_is_none():
    assert overall_severity([]) == "none"
