"""Offline-first, engine-neutral GameTitan scene/project contracts.

This module deliberately has no network, renderer, engine, or model dependencies.
It validates and serializes editable scene geometry; runtime adapters are separate.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from typing import Any

SCENE_SCHEMA = "dreamco.gametitan.scene.v1"
PROJECT_SCHEMA = "dreamco.gametitan.project.v1"
OBJECT_KINDS = frozenset(
    {"box", "sphere", "cylinder", "plane", "light", "camera", "spawn"}
)
MAX_OBJECTS = 500
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
_OBJECT_FIELDS = frozenset(
    {"id", "name", "kind", "position", "rotation", "scale", "dimensions", "color"}
)


class StudioValidationError(ValueError):
    """Raised when a scene violates the offline GameTitan project contract."""


def _vector(value: Any, label: str, *, positive: bool = False) -> list[float]:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise StudioValidationError(f"{label} must contain exactly three numbers")

    result: list[float] = []
    for item in value:
        if (
            isinstance(item, bool)
            or not isinstance(item, (int, float))
            or not math.isfinite(item)
        ):
            raise StudioValidationError(f"{label} values must be finite numbers")
        number = float(item)
        if positive and number <= 0:
            raise StudioValidationError(f"{label} values must be greater than zero")
        result.append(number)
    return result


class GameTitanStudioCore:
    """Create and validate local scene projects without performing external I/O."""

    def new_scene(
        self,
        *,
        project_id: str = "local-project",
        title: str = "Untitled GameTitan Project",
        grid_spacing: float = 1.0,
    ) -> dict[str, Any]:
        if not isinstance(project_id, str) or not _ID.fullmatch(project_id):
            raise StudioValidationError("project_id must be a safe stable identifier")
        if not isinstance(title, str) or not title.strip() or len(title) > 120:
            raise StudioValidationError("title must contain 1 to 120 characters")
        if (
            isinstance(grid_spacing, bool)
            or not isinstance(grid_spacing, (int, float))
            or not math.isfinite(grid_spacing)
            or grid_spacing <= 0
        ):
            raise StudioValidationError(
                "grid_spacing must be a finite number greater than zero"
            )
        return {
            "schema": SCENE_SCHEMA,
            "project": {"id": project_id, "title": title.strip(), "units": "meters"},
            "settings": {"grid_spacing": float(grid_spacing), "offline": True},
            "objects": [],
        }

    def validate_scene(self, scene: Any) -> dict[str, Any]:
        if not isinstance(scene, dict) or set(scene) != {
            "schema",
            "project",
            "settings",
            "objects",
        }:
            raise StudioValidationError(
                "scene must match the GameTitan scene schema exactly"
            )
        if scene.get("schema") != SCENE_SCHEMA:
            raise StudioValidationError("unsupported scene schema")

        project = scene.get("project")
        if not isinstance(project, dict) or set(project) != {"id", "title", "units"}:
            raise StudioValidationError("project metadata is invalid")
        if not isinstance(project.get("id"), str) or not _ID.fullmatch(project["id"]):
            raise StudioValidationError("project id is invalid")
        if (
            not isinstance(project.get("title"), str)
            or not project["title"].strip()
            or len(project["title"]) > 120
        ):
            raise StudioValidationError("project title is invalid")
        if project.get("units") != "meters":
            raise StudioValidationError(
                "only meter units are supported by this scaffold"
            )

        settings = scene.get("settings")
        if not isinstance(settings, dict) or set(settings) != {
            "grid_spacing",
            "offline",
        }:
            raise StudioValidationError("scene settings are invalid")
        spacing = settings.get("grid_spacing")
        if (
            isinstance(spacing, bool)
            or not isinstance(spacing, (int, float))
            or not math.isfinite(spacing)
            or spacing <= 0
        ):
            raise StudioValidationError(
                "grid_spacing must be a finite number greater than zero"
            )
        if settings.get("offline") is not True:
            raise StudioValidationError("GameTitan Studio scaffold must remain offline")

        objects = scene.get("objects")
        if not isinstance(objects, list) or len(objects) > MAX_OBJECTS:
            raise StudioValidationError(
                f"objects must be a list with at most {MAX_OBJECTS} entries"
            )
        seen: set[str] = set()
        for item in objects:
            if not isinstance(item, dict) or set(item) != _OBJECT_FIELDS:
                raise StudioValidationError(
                    "each scene object must match the object schema exactly"
                )
            object_id = item.get("id")
            if not isinstance(object_id, str) or not _ID.fullmatch(object_id):
                raise StudioValidationError("object id is invalid")
            if object_id in seen:
                raise StudioValidationError(f"duplicate object id: {object_id}")
            seen.add(object_id)
            if (
                not isinstance(item.get("name"), str)
                or not item["name"].strip()
                or len(item["name"]) > 80
            ):
                raise StudioValidationError(
                    "object name must contain 1 to 80 characters"
                )
            if item.get("kind") not in OBJECT_KINDS:
                raise StudioValidationError("unsupported scene object kind")
            _vector(item.get("position"), "position")
            _vector(item.get("rotation"), "rotation")
            _vector(item.get("scale"), "scale", positive=True)
            _vector(item.get("dimensions"), "dimensions", positive=True)
            if not isinstance(item.get("color"), str) or not _COLOR.fullmatch(
                item["color"]
            ):
                raise StudioValidationError(
                    "object color must be a six-digit hex color"
                )
        return copy.deepcopy(scene)

    def add_object(
        self,
        scene: dict[str, Any],
        *,
        object_id: str,
        kind: str,
        name: str | None = None,
        position=(0, 0, 0),
        rotation=(0, 0, 0),
        scale=(1, 1, 1),
        dimensions=(1, 1, 1),
        color: str = "#7eb6ff",
    ) -> dict[str, Any]:
        result = self.validate_scene(scene)
        if len(result["objects"]) >= MAX_OBJECTS:
            raise StudioValidationError(
                f"scene object limit of {MAX_OBJECTS} reached"
            )
        label = name or kind.title()
        item = {
            "id": object_id,
            "name": label,
            "kind": kind,
            "position": list(position),
            "rotation": list(rotation),
            "scale": list(scale),
            "dimensions": list(dimensions),
            "color": color,
        }
        result["objects"].append(item)
        return self.validate_scene(result)

    def update_object(
        self, scene: dict[str, Any], object_id: str, **changes: Any
    ) -> dict[str, Any]:
        result = self.validate_scene(scene)
        if not changes or not set(changes) <= (_OBJECT_FIELDS - {"id"}):
            raise StudioValidationError(
                "updates may change object fields only; id is immutable"
            )
        matches = [item for item in result["objects"] if item["id"] == object_id]
        if len(matches) != 1:
            raise StudioValidationError(f"unknown object id: {object_id}")
        for key, value in changes.items():
            matches[0][key] = (
                list(value)
                if key in {"position", "rotation", "scale", "dimensions"}
                else value
            )
        return self.validate_scene(result)

    def remove_object(self, scene: dict[str, Any], object_id: str) -> dict[str, Any]:
        result = self.validate_scene(scene)
        remaining = [item for item in result["objects"] if item["id"] != object_id]
        if len(remaining) == len(result["objects"]):
            raise StudioValidationError(f"unknown object id: {object_id}")
        result["objects"] = remaining
        return result

    def load_scene(self, content: str | bytes) -> dict[str, Any]:
        try:
            parsed = json.loads(content)
        except (TypeError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise StudioValidationError("scene file is not valid JSON") from exc
        return self.validate_scene(parsed)

    def export_scene(self, scene: dict[str, Any]) -> str:
        validated = self.validate_scene(scene)
        return (
            json.dumps(validated, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
        )

    def export_project(self, scene: dict[str, Any]) -> dict[str, Any]:
        validated = self.validate_scene(scene)
        canonical = json.dumps(
            validated, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        )
        return {
            "schema": PROJECT_SCHEMA,
            "project_id": validated["project"]["id"],
            "scene_sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
            "scene": validated,
            "build_boundary": {
                "runtime": "engine-neutral-adapter-required",
                "network_access": "disabled",
                "external_assets": "not-loaded-by-offline-scaffold",
                "production_release": "not-certified",
            },
        }
