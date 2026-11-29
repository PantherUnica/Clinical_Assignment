"""Shared test setup: make Stage/plot.py and Stage/scripts/*.py importable by name in tests."""

from __future__ import annotations

import sys
from pathlib import Path

STAGE = Path(__file__).resolve().parents[1]

for folder in (STAGE, STAGE / "scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
