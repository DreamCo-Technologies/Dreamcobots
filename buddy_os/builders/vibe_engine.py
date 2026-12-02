"""Deterministic, local-first multi-domain prototype scaffolder.

This module generates starter artifacts only. A generated hash proves byte
integrity, not that external toolchains ran or that a design is safe.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import re
import shlex
from pathlib import Path
from typing import Callable


DOMAINS = ("software", "3d_prototype", "hardware_invention", "video_game", "robotics")


@dataclass(frozen=True)
class VibeBuildRequest:
    project_name: str
    domain: str
    vibe_prompt: str
    constraints: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class VibeBuildArtifact:
    project_name: str
    domain: str
    workspace_path: str
    files_created: list[str]
    next_cli_command: str
    evidence_sha256: str
    timestamp_utc: str
    verification_status: str = "SCAFFOLDED_NOT_EXTERNALLY_VERIFIED"


def _safe_slug(value: str) -> str:
    """Validate a user-supplied name before deriving a filesystem component.

    Do not silently sanitize path traversal or absolute-path input: reject it so
    callers can distinguish invalid requests from harmless display-name cleanup.
    """
    if not isinstance(value, str):
        raise ValueError("project_name must be a string")
    raw = value.strip()
    if not raw or raw in {".", ".."}:
        raise ValueError("project_name must contain letters or digits")
    if any(ord(char) < 32 or ord(char) == 127 for char in raw):
        raise ValueError("project_name cannot contain control characters")
    if "/" in raw or "\\" in raw or Path(raw).is_absolute():
        raise ValueError("project_name cannot contain path separators or be absolute")
    slug = re.sub(r"[^a-z0-9]+", "-", raw.lower()).strip("-")
    if not slug or slug in {".", ".."}:
        raise ValueError("project_name must contain letters or digits")
    return slug[:64]


def _literal(value: str) -> str:
    return json.dumps(value, ensure_ascii=True)


class BuddyVibeEngine:
    """Create deterministic starter projects under a confined workspace root."""

    def __init__(self, output_root: Path = Path("workspace/builds")) -> None:
        self.output_root = output_root.resolve()

    def build(self, req: VibeBuildRequest) -> VibeBuildArtifact:
        if req.domain not in DOMAINS:
            raise ValueError(f"Unsupported domain: {req.domain!r}")
        if not req.project_name.strip() or not req.vibe_prompt.strip():
            raise ValueError("project_name and vibe_prompt are required")
        slug = _safe_slug(req.project_name)
        project_dir = (self.output_root / req.domain / slug).resolve()
        if not project_dir.is_relative_to(self.output_root):
            raise ValueError("Resolved project path escapes output_root")
        project_dir.mkdir(parents=True, exist_ok=True)

        builders: dict[str, Callable[[Path, VibeBuildRequest], tuple[list[str], list[str]]]] = {
            "software": self._software,
            "3d_prototype": self._cad,
            "hardware_invention": self._hardware,
            "video_game": self._game,
            "robotics": self._robotics,
        }
        files, command = builders[req.domain](project_dir, req)
        spec = {
            "schema_version": 1,
            "project_name": req.project_name,
            "domain": req.domain,
            "vibe_prompt": req.vibe_prompt,
            "constraints": list(req.constraints),
            "generated_files": sorted(files),
            "status": "starter_scaffold",
            "safety_note": "Not a safety, electrical, mechanical, or production certification.",
        }
        (project_dir / "VIBE_BLUEPRINT.json").write_text(
            json.dumps(spec, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        files = sorted(files + ["VIBE_BLUEPRINT.json"])
        file_hashes = {
            name: hashlib.sha256((project_dir / name).read_bytes()).hexdigest()
            for name in files
        }
        evidence = {
            "schema_version": 1,
            "project": req.project_name,
            "domain": req.domain,
            "files": file_hashes,
            "verification_status": "SCAFFOLDED_NOT_EXTERNALLY_VERIFIED",
        }
        digest = hashlib.sha256(
            json.dumps(evidence, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        evidence["evidence_sha256"] = digest
        (project_dir / "BUILD_EVIDENCE.json").write_text(
            json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        files.append("BUILD_EVIDENCE.json")
        return VibeBuildArtifact(
            project_name=req.project_name,
            domain=req.domain,
            workspace_path=str(project_dir),
            files_created=files,
            next_cli_command=command,
            evidence_sha256=digest,
            timestamp_utc=datetime.now(timezone.utc).isoformat(),
        )

    def _software(self, root: Path, req: VibeBuildRequest) -> tuple[list[str], str]:
        (root / "main.py").write_text(
            "from fastapi import FastAPI\n\n"
            f"app = FastAPI(title={_literal(req.project_name)})\n\n"
            "@app.get('/health')\ndef health():\n"
            "    return {'status': 'ok'}\n", encoding="utf-8")
        (root / "test_main.py").write_text(
            "from fastapi.testclient import TestClient\nfrom main import app\n\n"
            "def test_health():\n"
            "    response = TestClient(app).get('/health')\n"
            "    assert response.status_code == 200\n"
            "    assert response.json() == {'status': 'ok'}\n", encoding="utf-8")
        (root / "requirements.txt").write_text(
            "fastapi>=0.115,<1.0\nuvicorn[standard]>=0.30,<1.0\nhttpx>=0.27,<1.0\npytest>=8,<10\n",
            encoding="utf-8")
        (root / "README.md").write_text(
            "# Local Vibe App\\n\\n"
            "Install dependencies with python -m pip install -r requirements.txt.\\n\\n"
            "Run locally with uvicorn main:app --host 127.0.0.1 --port 8000.\\n"
            "Run tests with pytest -q.\\n\\n"
            "This is a starter scaffold, not a production-ready service. Add authentication, authorization, "
            "data retention, and human approval gates before exposing it.\\n",
            encoding="utf-8")
        return ["main.py", "test_main.py", "requirements.txt", "README.md"], "uvicorn main:app --host 127.0.0.1 --port 8000"

    def _cad(self, root: Path, req: VibeBuildRequest) -> tuple[list[str], str]:
        (root / "prototype.scad").write_text(
            f"// {req.project_name}\n// {_literal(req.vibe_prompt)}\n"
            "$fn = 48;\nwidth = 80; depth = 50; height = 25; wall = 2.5;\n"
            "difference() {\n"
            "  cube([width, depth, height], center=true);\n"
            "  translate([0, 0, wall]) cube([width-2*wall, depth-2*wall, height], center=true);\n"
            "}\n", encoding="utf-8")
        return ["prototype.scad"], f"openscad -o {shlex.quote(str(root / 'prototype.stl'))} {shlex.quote(str(root / 'prototype.scad'))}"

    def _hardware(self, root: Path, req: VibeBuildRequest) -> tuple[list[str], str]:
        (root / "bom.csv").write_text(
            "reference,part,quantity,purpose\n"
            "U1,MCU_PLACEHOLDER,1,Select part after electrical requirements review\n"
            "J1,CONNECTOR_PLACEHOLDER,1,Select connector and pinout after review\n"
            "C1,CAPACITOR_PLACEHOLDER,2,Determine values from power integrity analysis\n",
            encoding="utf-8")
        (root / "circuit_notes.md").write_text(
            f"# {req.project_name}\n\nConcept: {req.vibe_prompt}\n\n"
            "This is a planning starter, not a verified schematic or netlist. "
            "No component ratings, safety approvals, ERC, or PCB checks are implied.\n",
            encoding="utf-8")
        (root / "circuit_bom.py").write_text(
            '"""Unverified hardware planning BOM; validate every part before use."""\n'
            "COMPONENTS = [\n"
            "    {'reference': 'U1', 'part': 'MCU_PLACEHOLDER', 'quantity': 1},\n"
            "    {'reference': 'J1', 'part': 'CONNECTOR_PLACEHOLDER', 'quantity': 1},\n"
            "    {'reference': 'C1', 'part': 'CAPACITOR_PLACEHOLDER', 'quantity': 2},\n"
            "]\n",
            encoding="utf-8")
        (root / "INVENTION_DISCLOSURE.md").write_text(
            f"# Invention Disclosure Draft: {req.project_name}\n\n"
            f"## Concept\n{req.vibe_prompt}\n\n"
            "## Status and limitations\n"
            "This is an automatically generated disclosure template, not legal advice, "
            "a patentability opinion, a novelty search, or a verified engineering design. "
            "Add inventor details, dates, drawings, test records, prior-art review, and "
            "counsel-approved claims before relying on this document.\n",
            encoding="utf-8")
        return ["bom.csv", "circuit_notes.md", "circuit_bom.py", "INVENTION_DISCLOSURE.md"], f"Review {shlex.quote(str(root / 'bom.csv'))} and create a KiCad schematic before ERC."

    def _game(self, root: Path, req: VibeBuildRequest) -> tuple[list[str], str]:
        (root / "project.godot").write_text(
            '[application]\nconfig/name=' + _literal(req.project_name) +
            '\nconfig/features=PackedStringArray("4.2")\n', encoding="utf-8")
        (root / "player.gd").write_text(
            "extends CharacterBody2D\n\nconst SPEED := 240.0\n"
            "func _physics_process(delta: float) -> void:\n"
            "    var direction := Input.get_axis('ui_left', 'ui_right')\n"
            "    velocity.x = direction * SPEED\n"
            "    move_and_slide()\n", encoding="utf-8")
        return ["project.godot", "player.gd"], f"godot --headless --path {shlex.quote(str(root))} --editor --quit"

    def _robotics(self, root: Path, req: VibeBuildRequest) -> tuple[list[str], str]:
        (root / "controller.py").write_text(
            '"""Simulation-only bounded velocity example; not deployable safety control."""\n'
            "MAX_VELOCITY_MPS = 0.25\nSTOP_DISTANCE_M = 0.50\n\n"
            "def compute_safe_command(target_velocity: float, nearest_obstacle_m: float) -> dict:\n"
            "    if nearest_obstacle_m <= STOP_DISTANCE_M:\n"
            "        return {'velocity_mps': 0.0, 'state': 'STOP'}\n"
            "    bounded = max(-MAX_VELOCITY_MPS, min(MAX_VELOCITY_MPS, target_velocity))\n"
            "    return {'velocity_mps': bounded, 'state': 'SIMULATION_ONLY'}\n",
            encoding="utf-8")
        (root / "README.md").write_text(
            f"# {req.project_name}\n\n{req.vibe_prompt}\n\n"
            "Simulation starter only. Validate sensors, actuators, watchdogs, "
            "emergency stops, and physical safety independently before hardware use.\n",
            encoding="utf-8")
        return ["controller.py", "README.md"], f"python -m py_compile {shlex.quote(str(root / 'controller.py'))}"
