#!/usr/bin/env python3
"""Offline tests for buddy/gaming/quadtree_world_streamer.py."""

from __future__ import annotations

from pathlib import Path

from buddy.gaming.quadtree_world_streamer import QuadtreeWorldStreamer, TileCoord
from buddy.gaming.world_game_engine import HardwareBudget


def test_gps_to_tile_and_center_roundtrip(tmp_path: Path) -> None:
    streamer = QuadtreeWorldStreamer(
        workspace_dir=tmp_path,
        hardware=HardwareBudget(ram_gb=8.0, vram_gb=4.0, storage_free_gb=50.0, cpu_cores=4),
    )
    lat, lon = 43.0056, -88.8073
    coord = streamer.gps_to_tile_coord(lat, lon)
    assert isinstance(coord, TileCoord)
    c_lat, c_lon = streamer.tile_center_gps(coord)
    assert abs(c_lat - lat) < 0.02
    assert abs(c_lon - lon) < 0.02


def test_update_player_position_respects_tile_budget(tmp_path: Path) -> None:
    hw = HardwareBudget(ram_gb=8.0, vram_gb=4.0, storage_free_gb=50.0, cpu_cores=4)
    streamer = QuadtreeWorldStreamer(workspace_dir=tmp_path, hardware=hw)

    state = streamer.update_player_position(
        43.0056, -88.8073, world_name="Jefferson_County_Live"
    )

    assert state["active_tile_count"] > 0
    assert state["active_tile_count"] <= hw.max_active_tiles()
    assert state["max_tile_budget"] == 16
    assert state["production_ready"] is False
    master = Path(state["master_world_scene"])
    assert master.is_file()
    assert "WORLD_Jefferson_County_Live" in master.name
    assert len(state["loaded_new_tiles"]) == state["active_tile_count"]

    state2 = streamer.update_player_position(
        43.0156, -88.8073, world_name="Jefferson_County_Live"
    )
    assert state2["active_tile_count"] <= hw.max_active_tiles()
    assert Path(state2["master_world_scene"]).is_file()


def test_tile_scenes_written_offline(tmp_path: Path) -> None:
    streamer = QuadtreeWorldStreamer(
        workspace_dir=tmp_path,
        hardware=HardwareBudget(ram_gb=8.0, vram_gb=4.0, storage_free_gb=50.0, cpu_cores=4),
    )
    state = streamer.update_player_position(43.0056, -88.8073)
    for rec in state["tiles"]:
        path = Path(rec["scene_path"])
        assert path.is_file()
        text = path.read_text(encoding="utf-8")
        assert "[gd_scene" in text
        assert rec["tile_id"] in text
