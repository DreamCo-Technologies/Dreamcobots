"""Rotate Buddy private-data envelopes to the active AES-GCM key.

The keyring and active key ID are injected through the host secret manager:
BUDDY_WORLD_PRIVATE_DATA_KEYS and BUDDY_WORLD_PRIVATE_DATA_ACTIVE_KEY_ID.
No key material or private payload is printed.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from buddy.world.global_intelligence_hub import BuddyGlobalIntelligenceHub, DEFAULT_DB


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()

    hub = BuddyGlobalIntelligenceHub.from_environment(args.database)
    counts = hub.rotate_private_data_envelopes()
    print(json.dumps({"status": "rotated", "counts": counts, "key_usage": hub.private_data_key_usage()}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
