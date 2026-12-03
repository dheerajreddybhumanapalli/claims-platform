"""Fine-tune YOLOv8 for damage detection.

A COCO-pretrained YOLOv8 cannot recognise roof or window damage, which is why the
platform defaults to the deterministic tiling proposer. This script is the path to
real YOLO proposals: point it at a labelled dataset in YOLO format and it produces
the weights file you then set as ``CLAIM_YOLO_WEIGHTS``.

Expected dataset layout::

    data/damage_dataset/
    ├── data.yaml            # names: [roof_damage, window_damage, ...]
    ├── images/train/*.jpg
    ├── images/val/*.jpg
    ├── labels/train/*.txt
    └── labels/val/*.txt

Run::

    uv run python scripts/train_yolo.py --data data/damage_dataset/data.yaml --epochs 100
"""

import argparse
import sys
from pathlib import Path


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Fine-tune YOLOv8 for damage detection")
    p.add_argument("--data", required=True, help="Path to the YOLO data.yaml")
    p.add_argument("--model", default="yolov8n.pt", help="Base checkpoint")
    p.add_argument("--epochs", type=int, default=100)
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--batch", type=int, default=8)
    p.add_argument(
        "--out", default="models/damage_yolo.pt", help="Where to write the fine-tuned weights"
    )
    return p.parse_args()


def main() -> int:
    args = parse_args()
    data_yaml = Path(args.data)
    if not data_yaml.is_file():
        print(f"error: dataset config not found: {data_yaml}", file=sys.stderr)
        return 2

    try:
        from ultralytics import YOLO
    except ImportError:
        print("error: ultralytics not installed (run `uv sync`)", file=sys.stderr)
        return 3

    model = YOLO(args.model)
    results = model.train(
        data=str(data_yaml),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        project="models",
        name="damage_yolo",
        exist_ok=True,
    )

    best = Path(results.save_dir) / "weights" / "best.pt"
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if best.is_file():
        out.write_bytes(best.read_bytes())
        print(f"wrote {out} (from {best})")
    else:
        print(f"warning: {best} not found; check {results.save_dir}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
