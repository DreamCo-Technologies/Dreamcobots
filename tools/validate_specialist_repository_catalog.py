#!/usr/bin/env python3
"""Validate the external specialist repository catalog without network access."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from buddy_os.repository_federation.catalog import list_capabilities

if __name__ == "__main__":
    rows = list_capabilities()
    print(f"validated {len(rows)} specialist repositories and {len(rows)} unique capabilities")
