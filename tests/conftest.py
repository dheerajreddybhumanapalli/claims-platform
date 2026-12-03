"""Shared pytest configuration.

Keeps the CLIP model cache inside the workspace (gitignored) so repeated runs
do not re-download weights, and so CI can cache it.
"""

import os
from pathlib import Path

os.environ.setdefault("HF_HOME", str(Path(__file__).resolve().parents[1] / "data" / "hf"))
