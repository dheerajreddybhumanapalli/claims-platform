"""Real-model smoke test: tiling proposals + CLIP severity on a synthetic image.

Run:  HF_HOME=data/hf uv run python scripts/smoke_e2e.py
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PIL import Image, ImageDraw  # noqa: E402

from claims.vision.base import overall_severity  # noqa: E402
from claims.vision.clip_scorer import ClipSeverityScorer  # noqa: E402
from claims.vision.hybrid import HybridDetector  # noqa: E402
from claims.vision.proposals import TilingProposer  # noqa: E402


def synthetic_image() -> Image.Image:
    """A simple synthetic scene: two damaged-looking blocks on a light background."""
    img = Image.new("RGB", (640, 480), (200, 200, 200))
    d = ImageDraw.Draw(img)
    d.rectangle([40, 40, 300, 200], fill=(120, 120, 120))
    d.line([60, 60, 280, 180], fill=(40, 40, 40), width=6)
    d.rectangle([380, 60, 600, 220], fill=(90, 140, 190))
    d.line([400, 80, 580, 200], fill=(20, 20, 20), width=4)
    return img


def main() -> None:
    os.environ.setdefault("HF_HOME", str(Path("data/hf").resolve()))
    detector = HybridDetector(TilingProposer(grid=(2, 2)), ClipSeverityScorer())
    dets = detector.detect(synthetic_image())
    payload = {
        "regions": len(dets),
        "overall_severity": overall_severity(dets),
        "detections": [
            {
                "severity": d.severity,
                "confidence": d.confidence,
                "bbox": d.bbox.as_dict(),
                "model": d.model,
            }
            for d in dets
        ],
    }
    for d in dets:
        print(f"{d.severity:8s} {d.confidence:.3f} {d.bbox.as_dict()}", file=sys.stderr)
    print(json.dumps(payload))


if __name__ == "__main__":
    main()
