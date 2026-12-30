"""Pytest configuration for GaonReach Member 3 intelligence tests.

Ensures `backend/` is on `sys.path` so tests can import `app.intelligence`
regardless of the working directory from which `pytest` is run.
"""

from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
