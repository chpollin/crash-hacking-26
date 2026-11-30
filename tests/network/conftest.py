"""Make network/ importable as the scripts import each other (python network/build.py puts network/ on sys.path)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "network"))
