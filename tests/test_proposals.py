import pytest
from PIL import Image

from claims.vision.proposals import TilingProposer, YoloProposer


def test_tiling_covers_image():
    img = Image.new("RGB", (640, 480), "white")
    regions = TilingProposer(grid=(2, 2)).propose(img)
    assert len(regions) == 4
    assert all(r.x2 <= 640 and r.y2 <= 480 for r in regions)
    # no zero-area regions
    assert all(r.area > 0 for r in regions)
    # deterministic
    assert [r.as_dict() for r in regions] == [
        r.as_dict() for r in TilingProposer(grid=(2, 2)).propose(img)
    ]


def test_tiling_grid_3x3():
    regions = TilingProposer(grid=(3, 3)).propose(Image.new("RGB", (300, 300), "white"))
    assert len(regions) == 9


def test_yolo_requires_weights(tmp_path):
    img = Image.new("RGB", (640, 480), "white")
    missing = tmp_path / "nope.pt"
    with pytest.raises(FileNotFoundError) as exc:
        YoloProposer(weights=str(missing)).propose(img)
    assert "nope.pt" in str(exc.value)
