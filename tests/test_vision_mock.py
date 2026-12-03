from PIL import Image

from claims.vision.mock import MockDetector


def test_mock_is_deterministic():
    img = Image.new("RGB", (640, 480), "white")
    a = MockDetector().detect(img)
    b = MockDetector().detect(img)
    assert a == b
    assert len(a) == 4  # 640x480 is the 4-tile tier
    assert {d.severity for d in a} <= {"none", "minor", "moderate", "severe"}


def test_mock_small_image_uses_two_tiles():
    small = MockDetector().detect(Image.new("RGB", (320, 240), "white"))
    assert len(small) == 2


def test_mock_scales_with_image():
    small = MockDetector().detect(Image.new("RGB", (320, 240), "white"))
    big = MockDetector().detect(Image.new("RGB", (1280, 960), "white"))
    assert len(big) >= len(small)


def test_build_detector_mock():
    from claims.config import Settings
    from claims.vision import build_detector

    det = build_detector(Settings(vision_backend="mock"))
    assert isinstance(det, MockDetector)
