"""Resolve Media Studio's own packages before same-named repository folders.

The repository root also has a ``services`` folder without ``__init__.py``. When
pytest starts from the root, Python can bind ``services`` to that folder before the
real Media Studio package is on the path.
"""

from __future__ import annotations

import sys
from pathlib import Path

PACKAGE_ROOT = str(Path(__file__).resolve().parents[1])
if PACKAGE_ROOT in sys.path:
    sys.path.remove(PACKAGE_ROOT)
sys.path.insert(0, PACKAGE_ROOT)
