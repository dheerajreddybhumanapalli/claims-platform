import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "smoke_e2e.py"


def test_smoke_script_emits_valid_json():
    out = subprocess.run(
        [sys.executable, str(SCRIPT)],
        capture_output=True,
        text=True,
        timeout=1200,
    )
    assert out.returncode == 0, out.stderr
    payload = json.loads(out.stdout.strip().splitlines()[-1])
    assert payload["regions"] >= 1
    assert payload["overall_severity"] in {"none", "minor", "moderate", "severe"}
    assert payload["detections"], "expected at least one detection"
    for det in payload["detections"]:
        assert det["severity"] in {"none", "minor", "moderate", "severe"}
        assert 0.0 <= det["confidence"] <= 1.0
        assert set(det["bbox"]) == {"x1", "y1", "x2", "y2"}
