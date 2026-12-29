"""Unified entry point. Run locally with uvicorn and BUDDY_STUDIO_HOME."""

import os
from pathlib import Path

from .portal import create_app


def create_media_studio_app(evidence_root=None):
    root = Path(
        evidence_root
        or os.environ.get("BUDDY_STUDIO_HOME", Path.home() / ".buddy-studio")
    ).absolute()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    return create_app(root, dsn=os.environ.get("BUDDY_STUDIO_DSN"))


app = create_media_studio_app()
