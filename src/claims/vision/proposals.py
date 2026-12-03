"""Region proposers.

``TilingProposer`` is deterministic and needs no weights, so it is the default.
``YoloProposer`` is opt-in: it requires fine-tuned damage weights, because a
COCO-pretrained YOLOv8 cannot recognise roof or window damage.
"""

from pathlib import Path

from PIL import Image

from .base import Region


class TilingProposer:
    """Deterministic sliding grid over the image."""

    def __init__(self, grid: tuple[int, int] = (2, 2)):
        self.grid = grid

    def propose(self, image: Image.Image) -> list[Region]:
        w, h = image.size
        cols, rows = self.grid
        cw, ch = w / cols, h / rows
        out: list[Region] = []
        for r in range(rows):
            for c in range(cols):
                out.append(
                    Region(
                        x1=int(c * cw),
                        y1=int(r * ch),
                        x2=int((c + 1) * cw),
                        y2=int((r + 1) * ch),
                    )
                )
        return out


class YoloProposer:
    """YOLOv8 proposals. Requires fine-tuned damage weights."""

    def __init__(self, weights: str, conf: float = 0.25):
        self.weights = weights
        self.conf = conf

    def propose(self, image: Image.Image) -> list[Region]:
        path = Path(self.weights)
        if not path.is_file():
            raise FileNotFoundError(
                f"YOLO weights not found: {path}. Run scripts/train_yolo.py or leave "
                "CLAIM_YOLO_WEIGHTS empty to use TilingProposer."
            )
        from ultralytics import YOLO

        model = YOLO(str(path))
        results = model.predict(image, conf=self.conf, verbose=False)
        out: list[Region] = []
        for res in results:
            for box in res.boxes:
                x1, y1, x2, y2 = (int(v) for v in box.xyxy[0].tolist())
                out.append(Region(x1, y1, x2, y2))
        return out
