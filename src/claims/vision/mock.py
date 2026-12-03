"""Deterministic detector for tests and CI. No models, no network."""

from PIL import Image

from .base import Detection, Region


class MockDetector:
    model = "mock-v1"

    def detect(self, image: Image.Image) -> list[Detection]:
        w, h = image.size
        tiles = 2 if w * h < 640 * 480 else 4
        out: list[Detection] = []
        for i in range(tiles):
            x1 = (w // tiles) * i
            out.append(
                Detection(
                    label="damage",
                    confidence=round(0.5 + 0.1 * i, 2),
                    severity="moderate" if i % 2 == 0 else "minor",
                    bbox=Region(x1, 0, x1 + w // tiles, h),
                    model=self.model,
                )
            )
        return out
