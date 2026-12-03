"""Vision value types and interfaces."""

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from PIL import Image

SEVERITIES = ("none", "minor", "moderate", "severe")


@dataclass(frozen=True)
class Region:
    """Axis-aligned box in image pixel coordinates."""

    x1: int
    y1: int
    x2: int
    y2: int

    @property
    def area(self) -> int:
        return max(0, self.x2 - self.x1) * max(0, self.y2 - self.y1)

    def as_dict(self) -> dict:
        return {"x1": self.x1, "y1": self.y1, "x2": self.x2, "y2": self.y2}


@dataclass(frozen=True)
class Detection:
    label: str
    confidence: float
    severity: str
    bbox: Region
    model: str


@runtime_checkable
class DamageDetector(Protocol):
    def detect(self, image: Image.Image) -> list[Detection]:
        """Return every damage region found in ``image``."""
        ...


def clamp_severity(value: str) -> str:
    """Return ``value`` when it is a known severity, else ``"unknown"``."""
    return value if value in SEVERITIES else "unknown"


def overall_severity(detections: list[Detection]) -> str:
    """Highest severity across ``detections``; ``"none"`` when there are none."""
    if not detections:
        return "none"
    rank = {s: i for i, s in enumerate(SEVERITIES)}
    return max(detections, key=lambda d: rank.get(d.severity, -1)).severity
