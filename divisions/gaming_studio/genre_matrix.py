"""Shared GameTitan genre taxonomy and honest explicit-genre compilation.

The browser's DreamWords catalog is the canonical source; this adapter queries
it through the same bounded first-party runtime already used for compilation.
Catalog entries describe coverage; a missing subsystem is not executable code.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from .vibe_and_reverse_engine import VibeAndReverseEngine, canonical_json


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


    def suggest_game_parts(self, prompt: str) -> list[dict[str, Any]]:
        """Return generic mechanic candidates, not inferred preference history."""
        if not isinstance(prompt, str) or len(prompt) > 6000:
            raise ValueError("Describe favorite game parts in up to 6000 characters.")
        return self._node({"op": "part_suggestions", "prompt": prompt})["parts"]

    def plan_game_parts(self, ratings: list[dict[str, Any]], dims: int = 3) -> dict[str, Any]:
        """Plan only explicitly confirmed ratings, using the shared browser rules."""
        return self._node({"op": "part_plan", "ratings": ratings, "dims": dims})["plan"]

    def build_preference_project(
        self, ratings: list[dict[str, Any]], dims: int = 3,
        project_id: str | None = None, *, preview_only: bool = False,
    ) -> tuple[dict[str, Any], dict[str, Path]]:
        """Build the selected local slice; never certify an unfinished hybrid."""
        plan = self.plan_game_parts(ratings, dims)
        if not plan["preview"] or (plan["customRequired"] and preview_only is not True):
            raise UnsupportedGenreError(
                "Confirmed parts need custom implementation; request an explicit local preview if available."
            )
        pid = project_id if project_id is not None else "parts_" + hashlib.sha256(
            canonical_json(plan)
        ).hexdigest()[:20]
        preview = plan["preview"]
        ir = self.compile_vibe_prompt(preview["prompt"], pid, genre_id=preview["genre_id"])
        ir.pop("ir_sha256")
        ir["preference_plan"] = plan
        ir["provenance"]["preference_plan_status"] = "local_preview_only"
        ir["note"] = "Local preview only; the confirmed full design is recorded separately. " + ir["note"]
        ir = self._finalize(ir)
        return ir, self.build_all_targets(ir)
