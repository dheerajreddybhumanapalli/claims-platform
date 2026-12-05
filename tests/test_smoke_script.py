import json
import subprocess
import sys
from pathlib import Path


def test_smoke_script_runs_offline():
    repo = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "scripts/smoke_e2e.py"],
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["status"] == "assessed"
    assert len(payload["findings"]) == 3
    assert payload["fraud_risk"] == "low"
    assert payload["estimated_cost_low"] > 0


def test_eval_script_runs_offline():
    repo = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "scripts/run_evals.py"],
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["cases"] == 2
    assert report["schema_valid_rate"] == 1.0
    assert report["mean_cost_error_pct"] < 0.1
