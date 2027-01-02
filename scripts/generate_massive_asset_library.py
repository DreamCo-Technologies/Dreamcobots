#!/usr/bin/env python3
"""Original creator asset pack CLI; no generic boxes masquerading as job equipment."""

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from divisions.gaming_studio.asset_foundry import main

if __name__ == "__main__":
    main()
