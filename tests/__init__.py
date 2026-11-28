"""Suíte de testes. Garante que ``src/`` esteja no path mesmo sem ``pip install -e .``."""

import sys
from pathlib import Path

_SRC = str(Path(__file__).resolve().parent.parent / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)
