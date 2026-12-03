"""Computer-vision ports, region proposers and detectors."""

from .base import Detection, Region, overall_severity
from .hybrid import HybridDetector, build_detector
from .mock import MockDetector

__all__ = [
    "Detection",
    "Region",
    "overall_severity",
    "HybridDetector",
    "build_detector",
    "MockDetector",
]
