"""Standalone CLI wrapper for running the morphometrics pipeline directly.

Usage:
    python src/morphometrics/run_pipeline.py
"""

from __future__ import annotations

import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.morphometrics.pipeline import main


if __name__ == "__main__":
    raise SystemExit(main())
