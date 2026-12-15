#!/usr/bin/env python3
"""
Pytest verification suite for buddy/gaming/world_game_engine.py.

Verifies:
1. HardwareBudget active tile sizing and storage feasibility across geographic scopes.
2. RealWorldGameBuilder manifest generation, public GIS licensing, and CAD/interior toggles.
3. CleanRoomGameAnalyzer deterministic blueprint synthesis and IP guardrails.
4. HeadphoneAudioCopilot modes (silent, headphone_hints, architect_auditor, coop_teammate).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from buddy.gaming.world_game_engine import (
    CleanRoomGameAnalyzer,
    HardwareBudget,
    HeadphoneAudioCopilot,
    RealWorldGameBuilder,
)


def test_hardware_budget_active_tiles_scaling() -> None:
    edge_pc = HardwareBudget(ram_gb=8.0, vram_gb=4.0, storage_free_gb=50.0, cpu_cores=4)
    mid_pc = HardwareBudget(ram_gb=32.0, vram_gb=8.0, storage_free_gb=500.0, cpu_cores=8)
    workstation = HardwareBudget(
        ram_gb=128.0, vram_gb=24.0, storage_free_gb=4000.0, cpu_cores=32
    )

    assert edge_pc.max_active_tiles() == 16
    assert mid_pc.max_active_tiles() == 64
    assert workstation.max_active_tiles() == 256


def test_hardware_budget_scope_feasibility() -> None:
    mid_pc = HardwareBudget(ram_gb=32.0, vram_gb=8.0, storage_free_gb=100.0, cpu_cores=8)
    workstation = HardwareBudget(
        ram_gb=128.0, vram_gb=24.0, storage_free_gb=3000.0, cpu_cores=32
    )

    ok_city, msg_city = mid_pc.can_cache_scope("city")
    assert ok_city is True
    assert "4.0 GB" in msg_city

    ok_world_mid, msg_world_mid = mid_pc.can_cache_scope("world")
    assert ok_world_mid is False
    assert "2200.0 GB" in msg_world_mid
    assert "streaming" in msg_world_mid.lower()

    ok_world_ws, _ = workstation.can_cache_scope("world")
    assert ok_world_ws is True


def test_real_world_game_builder_manifest_and_gis_sources(tmp_path: Path) -> None:
    builder = RealWorldGameBuilder(workspace_dir=tmp_path)
    hw = HardwareBudget(ram_gb=32.0, vram_gb=12.0, storage_free_gb=500.0, cpu_cores=12)

    manifest = builder.plan_world_build(
        title="Jefferson County Sim",
        genre="construction_sim",
        scope="county",
        center_lat=43.0056,
        center_lon=-88.8073,
        hardware=hw,
        include_interiors=True,
        include_construction_physics=True,
    )

    project_id = manifest["spec"]["project_id"]
    assert project_id.startswith("GAME-")
    assert manifest["streaming_strategy"]["total_world_tiles_km2"] == 2_500
    assert manifest["streaming_strategy"]["max_resident_tiles_in_ram"] == 64
    assert manifest["streaming_strategy"]["local_full_cache_feasible"] is True

    sources = manifest["spec"]["gis_sources"]
    assert len(sources) >= 3
    assert all(src["commercial_allowed"] is True for src in sources)

    gates = manifest["verification_gates"]
    assert "godot_headless_frame_tick_check" in gates
    assert "structural_load_bearing_erc_check" in gates
    assert "interior_navmesh_clearance_check" in gates

    assert manifest["readiness"]["production_ready"] is False

    manifest_file = tmp_path / project_id / "world_build_manifest.json"
    assert manifest_file.is_file()
    loaded = json.loads(manifest_file.read_text(encoding="utf-8"))
    assert loaded["spec"]["title"] == "Jefferson County Sim"


def test_real_world_game_builder_optional_cad_and_interiors_disabled(
    tmp_path: Path,
) -> None:
    builder = RealWorldGameBuilder(workspace_dir=tmp_path)
    hw = HardwareBudget(ram_gb=16.0, vram_gb=6.0, storage_free_gb=120.0, cpu_cores=6)

    manifest = builder.plan_world_build(
        title="Global Street Racer",
        genre="racing",
        scope="world",
        center_lat=41.8781,
        center_lon=-87.6298,
        hardware=hw,
        include_interiors=False,
        include_construction_physics=False,
    )

    assert manifest["streaming_strategy"]["local_full_cache_feasible"] is False
    assert manifest["engines"]["cad_structural_solver"] == "disabled"
    assert manifest["engines"]["interior_procedural_generator"] == "disabled"
    assert "skip_cad" in manifest["verification_gates"]
    assert "skip_interior" in manifest["verification_gates"]


def test_project_id_determinism(tmp_path: Path) -> None:
    builder = RealWorldGameBuilder(workspace_dir=tmp_path)
    hw = HardwareBudget(ram_gb=16.0, vram_gb=6.0, storage_free_gb=120.0, cpu_cores=6)

    m1 = builder.plan_world_build("Test City", "fps", "city", 40.0, -80.0, hw)
    m2 = builder.plan_world_build("Test City", "fps", "city", 40.0, -80.0, hw)
    assert m1["spec"]["project_id"] == m2["spec"]["project_id"]


def test_clean_room_game_analyzer_output() -> None:
    analyzer = CleanRoomGameAnalyzer()
    bp = analyzer.synthesize_original_blueprint(
        observed_mechanics=["Grapple Hook", "Wall Run"],
        target_genre="platformer",
    )
    assert bp["clean_room_certified"] is True
    assert bp["target_genre"] == "platformer"
    assert bp["blueprint_id"].startswith("BP-")
    names = {item["mechanic"] for item in bp["extracted_systems"]}
    assert names == {"Grapple Hook", "Wall Run"}
    assert "original" in bp["ip_guardrail"].lower()


def test_headphone_audio_copilot_modes() -> None:
    silent = HeadphoneAudioCopilot(mode="silent")
    assert silent.process_game_state_tick({"player_stuck_seconds": 99})["action"] == "none"

    hints = HeadphoneAudioCopilot(mode="headphone_hints")
    stuck = hints.process_game_state_tick(
        {"player_stuck_seconds": 25, "nearest_objective": "north ridge"}
    )
    assert stuck["action"] == "ping_minimap"
    assert "north ridge" in stuck["spoken_cue"]

    auditor = HeadphoneAudioCopilot(mode="architect_auditor")
    stress = auditor.process_game_state_tick({"structural_stress_ratio": 0.9})
    assert stress["action"] == "highlight_beam_red"

    coop = HeadphoneAudioCopilot(mode="coop_teammate")
    cue = coop.process_game_state_tick({})
    assert cue["action"] == "ai_bot_execute_flank"
