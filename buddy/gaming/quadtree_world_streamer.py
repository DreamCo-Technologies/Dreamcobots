#!/usr/bin/env python3
"""
Multi-Tile County/State/Planet Quadtree World Streamer
(buddy/gaming/quadtree_world_streamer.py)

Streams a sliding window of 1km x 1km GIS/Godot (.tscn) spatial tiles around
player GPS coordinates within HardwareBudget.max_active_tiles(). Offline-safe:
synthesizes local GeoJSON when none is present.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from buddy.gaming.gis_tile_importer import GISTileImporter, METERS_PER_DEG_LAT
from buddy.gaming.world_game_engine import HardwareBudget


@dataclass(frozen=True)
class TileCoord:
    gx: int
    gy: int

    @property
    def tile_id(self) -> str:
        gx_str = f"m{abs(self.gx)}" if self.gx < 0 else str(self.gx)
        gy_str = f"m{abs(self.gy)}" if self.gy < 0 else str(self.gy)
        return f"QTILE_{gx_str}_{gy_str}"


@dataclass
class ActiveTileRecord:
    tile_id: str
    gx: int
    gy: int
    center_lat: float
    center_lon: float
    offset_x_m: float
    offset_z_m: float
    distance_tiles: float
    scene_path: str


class QuadtreeWorldStreamer:
    """Sliding-window 1km tile streamer bounded by hardware budget."""

    def __init__(
        self,
        workspace_dir: Path = Path("build/gametitan_stream"),
        tile_size_m: float = 1000.0,
        hardware: HardwareBudget | None = None,
    ) -> None:
        self.workspace_dir = workspace_dir
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        self.tile_size_m = tile_size_m
        self.hardware = hardware or HardwareBudget(
            ram_gb=16.0, vram_gb=6.0, storage_free_gb=120.0, cpu_cores=8
        )
        self._deg_lat_step = self.tile_size_m / METERS_PER_DEG_LAT
        self._active_tiles: dict[str, ActiveTileRecord] = {}

    def _deg_lon_step(self, lat: float) -> float:
        meters_per_deg_lon = METERS_PER_DEG_LAT * max(0.1, math.cos(math.radians(lat)))
        return self.tile_size_m / meters_per_deg_lon

    def gps_to_tile_coord(self, lat: float, lon: float) -> TileCoord:
        gy = math.floor(lat / self._deg_lat_step)
        gx = math.floor(lon / self._deg_lon_step(lat))
        return TileCoord(gx=gx, gy=gy)

    def tile_center_gps(self, coord: TileCoord) -> tuple[float, float]:
        center_lat = (coord.gy + 0.5) * self._deg_lat_step
        center_lon = (coord.gx + 0.5) * self._deg_lon_step(center_lat)
        return round(center_lat, 6), round(center_lon, 6)

    def compute_streaming_ring(self, center: TileCoord) -> list[tuple[TileCoord, float]]:
        max_tiles = self.hardware.max_active_tiles()
        radius = max(1, int(math.sqrt(max_tiles) // 2))

        candidates: list[tuple[TileCoord, float]] = []
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                dist = math.hypot(dx, dy)
                if dist <= radius + 0.5:
                    candidates.append(
                        (TileCoord(center.gx + dx, center.gy + dy), round(dist, 3))
                    )

        candidates.sort(key=lambda item: (item[1], item[0].gx, item[0].gy))
        return candidates[:max_tiles]

    def _ensure_tile_scene(
        self, coord: TileCoord, center_lat: float, center_lon: float
    ) -> Path:
        scene_path = self.workspace_dir / f"{coord.tile_id}.tscn"
        if scene_path.is_file():
            return scene_path

        geojson_dir = self.workspace_dir / "geojson"
        geojson_dir.mkdir(parents=True, exist_ok=True)
        geojson_path = geojson_dir / f"{coord.tile_id}.geojson"

        if not geojson_path.is_file():
            d_lat = self._deg_lat_step * 0.12
            d_lon = self._deg_lon_step(center_lat) * 0.12
            sample_fc = {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {
                            "parcel_id": f"PARCEL-{coord.tile_id}",
                            "building": "mixed_use",
                            "height": 9.6,
                            "zoning": "MIXED",
                        },
                        "geometry": {
                            "type": "Polygon",
                            "coordinates": [
                                [
                                    [center_lon - d_lon, center_lat - d_lat],
                                    [center_lon + d_lon, center_lat - d_lat],
                                    [center_lon + d_lon, center_lat + d_lat],
                                    [center_lon - d_lon, center_lat + d_lat],
                                    [center_lon - d_lon, center_lat - d_lat],
                                ]
                            ],
                        },
                    }
                ],
            }
            geojson_path.write_text(json.dumps(sample_fc, indent=2), encoding="utf-8")

        importer = GISTileImporter(origin_lat=center_lat, origin_lon=center_lon)
        return importer.import_geojson_to_godot_scene(
            geojson_path=geojson_path,
            output_dir=self.workspace_dir,
            tile_id=coord.tile_id,
            generate_interiors=True,
        )

    def update_player_position(
        self,
        player_lat: float,
        player_lon: float,
        world_name: str = "DreamCo_RealWorld",
    ) -> dict[str, Any]:
        anchor = self.gps_to_tile_coord(player_lat, player_lon)
        ring = self.compute_streaming_ring(anchor)
        desired_ids = {coord.tile_id for coord, _ in ring}

        evicted = [tid for tid in self._active_tiles if tid not in desired_ids]
        for tid in evicted:
            del self._active_tiles[tid]

        loaded_new: list[str] = []
        for coord, dist in ring:
            c_lat, c_lon = self.tile_center_gps(coord)
            scene_path = self._ensure_tile_scene(coord, c_lat, c_lon)
            if coord.tile_id not in self._active_tiles:
                loaded_new.append(coord.tile_id)

            offset_x = round((coord.gx - anchor.gx) * self.tile_size_m, 3)
            offset_z = round(-(coord.gy - anchor.gy) * self.tile_size_m, 3)

            self._active_tiles[coord.tile_id] = ActiveTileRecord(
                tile_id=coord.tile_id,
                gx=coord.gx,
                gy=coord.gy,
                center_lat=c_lat,
                center_lon=c_lon,
                offset_x_m=offset_x,
                offset_z_m=offset_z,
                distance_tiles=dist,
                scene_path=str(scene_path),
            )

        master_scene = self._write_stitched_world_scene(
            world_name, anchor, player_lat, player_lon
        )
        return {
            "world_name": world_name,
            "player_gps": {"lat": player_lat, "lon": player_lon},
            "anchor_tile": anchor.tile_id,
            "active_tile_count": len(self._active_tiles),
            "max_tile_budget": self.hardware.max_active_tiles(),
            "loaded_new_tiles": loaded_new,
            "evicted_tiles": evicted,
            "master_world_scene": str(master_scene),
            "tiles": [asdict(rec) for rec in self._active_tiles.values()],
            "production_ready": False,
        }

    def _write_stitched_world_scene(
        self,
        world_name: str,
        anchor: TileCoord,
        player_lat: float,
        player_lon: float,
    ) -> Path:
        safe_world = "".join(c if c.isalnum() or c in "_-" else "_" for c in world_name)
        master_path = self.workspace_dir / f"WORLD_{safe_world}.tscn"

        sorted_tiles = sorted(
            self._active_tiles.values(),
            key=lambda r: (r.distance_tiles, r.gx, r.gy),
        )

        lines: list[str] = [
            f"[gd_scene load_steps={len(sorted_tiles) + 1} format=3]",
            "",
        ]

        for idx, rec in enumerate(sorted_tiles, start=1):
            lines.append(
                f'[ext_resource type="PackedScene" path="res://{rec.tile_id}.tscn" id="{idx}"]'
            )

        lines.extend(
            [
                "",
                f'[node name="{safe_world}" type="Node3D"]',
                f'metadata/anchor_tile = "{anchor.tile_id}"',
                f"metadata/player_lat = {player_lat}",
                f"metadata/player_lon = {player_lon}",
                "",
            ]
        )

        for idx, rec in enumerate(sorted_tiles, start=1):
            lines.extend(
                [
                    f'[node name="{rec.tile_id}" parent="." instance=ExtResource("{idx}")]',
                    f"transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, {rec.offset_x_m}, 0, {rec.offset_z_m})",
                    "",
                ]
            )

        master_path.write_text("\n".join(lines), encoding="utf-8")
        return master_path
