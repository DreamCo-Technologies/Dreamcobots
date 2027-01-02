"""Shared GameTitan genre taxonomy and honest explicit-genre compilation.

The browser's DreamWords catalog is the canonical source; this adapter queries
it through the same bounded first-party runtime already used for compilation.
Catalog entries describe coverage; a missing subsystem is not executable code.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from .vibe_and_reverse_engine import VibeAndReverseEngine


class UnsupportedGenreError(ValueError):
    """No local genre runtime exists for the requested mechanics yet."""


class UniversalGenreEngine(VibeAndReverseEngine):
    def list_supported_genres(self) -> list[dict[str, Any]]:
        """List recognized categories with their actual local coverage status."""
        return self._node({"op": "genre_catalog"})["genres"]

    def detect_genre(
        self, prompt: str, explicit_genre: str | None = None,
    ) -> dict[str, Any]:
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 6000:
            raise ValueError("Use a nonempty prompt of at most 6000 characters.")
        if explicit_genre is not None:
            match = next((g for g in self.list_supported_genres() if g["id"] == explicit_genre), None)
            if match is None:
                raise UnsupportedGenreError("Unknown genre ID; choose a catalog category.")
            return match
        matches = self._node({"op": "genre_detect", "prompt": prompt})["genres"]
        if not matches:
            raise UnsupportedGenreError("Unknown genre; describe its mechanics or choose a catalog category.")
        return matches[0]

    def build_genre_project(
        self, prompt: str, explicit_genre: str | None = None,
        project_id: str | None = None,
    ) -> tuple[dict[str, Any], dict[str, Path]]:
        record = self.detect_genre(prompt, explicit_genre)
        if record["status"] == "custom_required":
            raise UnsupportedGenreError(
                f'{record["label"]} needs custom implementation: {", ".join(record["missing"])}'
            )
        # Catalog ID selects the actual runtime kind. Missing systems remain
        # attached to provenance instead of being injected as unevaluated rules.
        pid = project_id if project_id is not None else "genre_" + hashlib.sha256(
            (record["id"] + "\n" + prompt).encode()
        ).hexdigest()[:20]
        ir = self.compile_vibe_prompt(prompt, pid, genre_id=record["id"])
        return ir, self.build_all_targets(ir)
