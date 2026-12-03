"""Hybrid detector: region proposals (YOLOv8 or tiling) + ViT zero-shot severity."""

from PIL import Image

from .base import SEVERITIES, DamageDetector, Detection

_SEV_RANK = {s: i for i, s in enumerate(SEVERITIES)}


class HybridDetector:
    """Propose regions, then score each crop's severity with CLIP."""

    def __init__(self, proposer, scorer, min_confidence: float = 0.0):
        self.proposer = proposer
        self.scorer = scorer
        self.min_confidence = min_confidence
        self.model = f"hybrid({type(proposer).__name__}+{type(scorer).__name__})"

    def detect(self, image: Image.Image) -> list[Detection]:
        out: list[Detection] = []
        for region in self.proposer.propose(image):
            crop = image.crop((region.x1, region.y1, region.x2, region.y2))
            if crop.width < 8 or crop.height < 8:
                continue
            severity, confidence = self.scorer.score(crop)
            if confidence < self.min_confidence:
                continue
            out.append(
                Detection(
                    label="damage",
                    confidence=round(float(confidence), 4),
                    severity=severity,
                    bbox=region,
                    model=self.model,
                )
            )
        return out


def build_detector(settings) -> DamageDetector:
    """Pick the adapter named by ``settings.vision_backend``."""
    if settings.vision_backend == "mock":
        from .mock import MockDetector

        return MockDetector()

    from .clip_scorer import ClipSeverityScorer
    from .proposals import TilingProposer, YoloProposer

    proposer = (
        YoloProposer(weights=settings.yolo_weights, conf=settings.detection_conf)
        if settings.yolo_weights
        else TilingProposer()
    )
    return HybridDetector(proposer, ClipSeverityScorer(settings.clip_model))
