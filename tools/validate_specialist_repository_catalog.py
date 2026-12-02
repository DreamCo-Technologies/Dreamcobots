#!/usr/bin/env python3
"""Validate the central specialist catalog; optionally verify live remote manifests/contracts."""
from pathlib import Path
import argparse
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from buddy_os.repository_federation.catalog import list_capabilities, validate_all_remote_specialists

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--remote", action="store_true",
                        help="fetch and validate all allowlisted remote manifests and Buddy contracts")
    args = parser.parse_args()
    rows = list_capabilities()
    print(f"validated {len(rows)} specialist repositories and {len(rows)} unique capabilities")
    if args.remote:
        result = validate_all_remote_specialists()
        print(f"validated {result['manifests']} remote manifests and {result['contracts']} Buddy contracts")
