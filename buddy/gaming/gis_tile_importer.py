#!/usr/bin/env python3
"""
Offline GIS → Godot scene importer for DreamCo GameTitan.

Synthesizes .tscn building/parcel scenes from local GeoJSON only.
Does not call external map APIs.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

# Approximate meters per degree latitude (WGS84 mid-latitudes).
METERS_PER_DEG_LAT = 111_320.0


class GISTileImporter:
    """Import a local GeoJSON FeatureCollection into a minimal Godot 4 .tscn tile."""

    def __init__(self, origin_lat: float, origin_lon: float) -> None:
        self.origin_lat = origin_lat
        self.origin_lon = origin_lon

    def import_geojson_to_godot_scene(
        self,
        geojson_path: Path,
        output_dir: Path,
        tile_id: str,
        generate_interiors: bool = True,
    ) -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        scene_path = output_dir / f"{tile_id}.tscn"

        features: list[dict[str, Any]] = []
        if geojson_path.is_file():
            payload = json.loads(geojson_path.read_text(encoding="utf-8"))
            features = list(payload.get("features") or [])

        lines: list[str] = [
            "[gd_scene load_steps=1 format=3]",
            "",
            f'[node name="{tile_id}" type="Node3D"]',
            f'metadata/tile_id = "{tile_id}"',
            f"metadata/origin_lat = {self.origin_lat}",
            f"metadata/origin_lon = {self.origin_lon}",
            f"metadata/generate_interiors = {str(generate_interiors).lower()}",
            "",
        ]

        for idx, feature in enumerate(features):
            props = feature.get("properties") or {}
            building_id = str(props.get("parcel_id") or f"Building_{idx}")
            height = float(props.get("height") or 9.6)
            width = 12.0
            depth = 10.0
            lines.extend(
                [
                    f'[node name="{building_id}" type="StaticBody3D" parent="."]',
                    f'metadata/zoning = "{props.get("zoning", "MIXED")}"',
                    "",
                    f'[node name="Mesh" type="CSGBox3D" parent="{building_id}"]',
                    f"size = Vector3({width}, {height}, {depth})",
                    "",
                ]
            )

        if not features:
            lines.extend(
                [
                    '[node name="PlaceholderParcel" type="StaticBody3D" parent="."]',
                    '[node name="Mesh" type="CSGBox3D" parent="PlaceholderParcel"]',
                    "size = Vector3(20, 6.4, 16)",
                    "",
                ]
            )

        scene_path.write_text("\n".join(lines), encoding="utf-8")
        return scene_path
