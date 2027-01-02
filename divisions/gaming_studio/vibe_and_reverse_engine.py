"""Offline GameTitan compiler for original prototypes and authorized studies.

The JavaScript world runtime is authoritative for game rules (including 4D).
This Python adapter uses only fixed, first-party Node entry points; source files
under study are parsed, not imported or executed. Authorization is an explicit
attestation bound to input bytes, not independent proof of ownership.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .unified_game_ir import validate_game_ir

ALLOWED_LICENSES = frozenset({
    "MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "CC0-1.0",
    "CC-BY-4.0", "Zlib", "PROPRIETARY_USER_OWNED", "EXPLICIT_OWNER_PERMISSION",
})
ROOT = Path(__file__).resolve().parents[2]
MAX_INPUT_BYTES = 2_000_000
MAX_SOURCE_FILES = 100
MAX_SOURCE_ENTRIES = 1000
MAX_SOURCE_FILE_BYTES = 200_000
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
RUNTIME_FILES = ("world-sims.js", "world-engine.js", "world-view.js", "world-play.js")
NODE_SCRIPT = r"""
import { readFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
const dir = process.argv[1];
globalThis.window = globalThis;
for (const name of ['world-sims.js','world-engine.js','world-view.js','world-play.js','maker-words.js','maker-share.js']) {
  await import(pathToFileURL(resolve(dir, name)));
}
let raw = '';
for await (const chunk of process.stdin) raw += chunk;
const request = JSON.parse(raw);
const W = globalThis.DreamWorld, D = globalThis.DreamWords;
if (request.op === 'part_suggestions') {
  console.log(JSON.stringify({parts:D.gamePartSuggestions(request.prompt)}));
} else if (request.op === 'part_plan') {
  console.log(JSON.stringify({plan:D.planGameParts(request.ratings, request.dims)}));
} else if (request.op === 'genre_catalog') {
  console.log(JSON.stringify({genres:D.genreCatalog()}));
} else if (request.op === 'genre_detect') {
  console.log(JSON.stringify({genres:D.genreMatches(request.prompt).map(g=>D.genreCatalog().find(row=>row.id===g.id))}));
} else if (request.op === 'telemetry') {
  const report=D.telemetry(request.frames);
  console.log(JSON.stringify({...report,suggestedOriginalPrompt:D.telemetryPrompt(report)}));
} else if (request.op === 'compile') {
  const parsed = D.world(request.prompt, null, request.genre_id);
  if (parsed.customRequired) {
    console.log(JSON.stringify({blocked:parsed.note,genres:parsed.genres}));
    process.exit(0);
  }
  const built = W.make(parsed.spec);
  if (!built.test.won) throw new Error('Not playable');
  const s = W.create(built.spec);
  const entities = [{id:'player', kind:'player', position:s.p.at.slice(0,3), w:s.p.at[3]}];
  for (const [group, kind] of [['items','objective'],['foes',s.spec.kind==='city'?'pedestrian':s.spec.kind==='target'?'target':'npc'],['rivals','vehicle']]) {
    (s[group]||[]).forEach((e,i)=>entities.push({id:group+'_'+i,kind,position:e.at.slice(0,3),w:e.at[3]}));
  }
  if(s.spec.kind==="tabletop"){
    const board=W.boardView(s);
    board.cells.forEach((cell,i)=>entities.push({id:"board_cell_"+i,kind:"board_cell",position:[i%Math.max(1,board.columns),Math.floor(i/Math.max(1,board.columns)),0],w:0,label:cell.label}));
  }
  const genreRecords = (parsed.genres||[]).map(id=>D.genreCatalog().find(g=>g.id===id));
  console.log(JSON.stringify({world:built.spec, playtest:built.test, note:[parsed.note,built.note].filter(Boolean).join(' '), entities, genres:genreRecords}));
} else if (request.op === 'export') {
  const spec = W.clean(request.world);
  if (!W.playtest(spec).won) throw new Error('World failed automated playtest');
  const allowed = new Set(['world-sims.js','world-engine.js','world-view.js','world-play.js']);
  globalThis.fetch = async name => {
    if (!allowed.has(name)) throw new Error('Unexpected export dependency');
    return {ok:true,text:()=>readFile(resolve(dir,name),'utf8')};
  };
  console.log(JSON.stringify({html:await DreamShare.game(spec, null, null)}));
} else throw new Error('Unknown operation');
"""
HEADLESS_SCRIPT = """// Runs the same first-party engine and objective checks as browser play.
import {readFile} from 'node:fs/promises';
globalThis.window=globalThis;
await import('./world-sims.js');
await import('./world-engine.js');
const ir=JSON.parse(await readFile(new URL('./unified_ir.json',import.meta.url),'utf8'));
const test=DreamWorld.playtest(ir.world);
console.log(JSON.stringify({project_id:ir.project_id,kind:ir.world.kind,activity:ir.world.activity||null,dims:ir.world.dims,...test}));
if (!test.won) process.exitCode=1;
"""


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class AuthorizationReceipt:
    """Caller attestation, verified only for scope and matching content digest."""

    license_id: str
    evidence_ref: str
    content_sha256: str

    def validate(self, data: bytes) -> dict[str, str]:
        if (
            self.license_id not in ALLOWED_LICENSES
            or not isinstance(self.evidence_ref, str)
            or not 5 <= len(self.evidence_ref.strip()) <= 200
            or self.content_sha256 != sha256(data)
        ):
            raise PermissionError("Code Trust Gate: explicit authorization and matching input digest required.")
        return {
            "license": self.license_id,
            "evidence_ref_sha256": sha256(self.evidence_ref.strip().encode()),
            "source_sha256": self.content_sha256,
            "authorization_status": "user_attested_not_independently_verified",
        }


def _project_id(value: str) -> str:
    if not isinstance(value, str) or not SAFE_ID.fullmatch(value):
        raise ValueError("project_id must contain only 1–64 safe identifier characters.")
    return value


def _bounded_source(source_dir: Path) -> tuple[bytes, list[bytes]]:
    """Snapshot bounded Python sources without following links or executing files."""
    root = Path(source_dir)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Source must be a local, non-symlink directory.")
    entries = 0
    manifest: list[dict[str, str]] = []
    sources: list[bytes] = []
    total = 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        dirs.sort()
        files.sort()
        entries += len(dirs) + len(files)
        if entries > MAX_SOURCE_ENTRIES:
            raise ValueError("Source tree exceeds entry limit.")
        for name in dirs + files:
            if (Path(directory) / name).is_symlink():
                raise ValueError("Symlinked source entries are not allowed.")
        for name in files:
            if not name.endswith(".py"):
                continue
            path = Path(directory) / name
            if len(sources) >= MAX_SOURCE_FILES or not path.is_file():
                raise ValueError("Source file limit exceeded or unsupported file.")
            with path.open("rb") as stream:
                data = stream.read(MAX_SOURCE_FILE_BYTES + 1)
            total += len(data)
            if len(data) > MAX_SOURCE_FILE_BYTES or total > MAX_INPUT_BYTES:
                raise ValueError("Source byte limit exceeded.")
            sources.append(data)
            manifest.append({"path": path.relative_to(root).as_posix(), "sha256": sha256(data)})
    if not sources:
        raise ValueError("No Python sources supplied.")
    return canonical_json(manifest), sources


def source_manifest_sha256(source_dir: Path) -> str:
    """Digest for a caller to bind an explicit source authorization to a snapshot."""
    return sha256(_bounded_source(source_dir)[0])


class VibeAndReverseEngine:
    def __init__(self, workspace_dir: Path = Path("workspace/gaming_studio")) -> None:
        self.workspace_dir = Path(workspace_dir)

    @staticmethod
    def _node(request: dict[str, Any]) -> dict[str, Any]:
        encoded = canonical_json(request)
        if len(encoded) > MAX_INPUT_BYTES:
            raise ValueError("Compiler input exceeds size limit.")
        node = shutil.which("node")
        if not node:
            raise RuntimeError("Node is required for the existing DreamCo runtime.")
        # Fixed program; the user prompt is input data only.
        result = subprocess.run(
            [node, "--input-type=module", "-e", NODE_SCRIPT, str(ROOT / "website")],
            input=encoded, capture_output=True, timeout=90, check=False,
        )
        if result.returncode:
            raise ValueError("GameTitan runtime rejected the request or could not playtest it.")
        return json.loads(result.stdout)

    @staticmethod
    def _finalize(ir: dict[str, Any]) -> dict[str, Any]:
        validate_game_ir(ir)
        ir["ir_sha256"] = sha256(canonical_json(ir))
        return ir

    def compile_vibe_prompt(self, prompt: str, project_id: str | None = None, *, genre_id: str | None = None) -> dict[str, Any]:
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 6000:
            raise ValueError("Use a nonempty prompt of at most 6000 characters.")
        clean = prompt.strip()
        pid = _project_id(project_id if project_id is not None else "vibe_" + sha256(clean.encode())[:12])
        built = self._node({"op": "compile", "prompt": clean, "genre_id": genre_id})
        if built.get("blocked"):
            raise ValueError(built["blocked"])
        entities = [
            {**entry, "estimated_bytes": 128}
            for entry in built["entities"]
        ]
        return self._finalize({
            "schema": "dreamco.gametitan.unified_ir.v1",
            "project_id": pid,
            "origin": "vibe_prompt",
            "world": built["world"],
            "mode": "simulation" if built["world"]["kind"] == "simulation" else "game",
            "tick_rate_hz": 60,
            "entities": entities,
            "events": [{"target": entry["id"], "kind": "spawn"} for entry in entities],
            "budget": {"max_entities": 128, "max_estimated_bytes": 32768},
            "playtest": built["playtest"],
            "note": built["note"],
            "genres": built["genres"],
            "provenance": {
                "source_type": "original_prompt",
                "prompt_sha256": sha256(clean.encode()),
                "genre_ids": [genre["id"] for genre in built["genres"]],
            },
        })

    def reverse_engineer_from_telemetry(
        self, project_id: str, telemetry_frames: list[dict[str, Any]],
        authorization: AuthorizationReceipt | None = None, *, original_prompt: str | None = None,
    ) -> dict[str, Any]:
        """Analyze motion and build a new original genre prototype, not a clone."""
        pid = _project_id(project_id)
        if authorization is None:
            raise PermissionError("Code Trust Gate: telemetry requires explicit authorization.")
        encoded = canonical_json(telemetry_frames)
        if len(encoded) > MAX_INPUT_BYTES:
            raise ValueError("Telemetry exceeds input limit.")
        receipt = authorization.validate(encoded)
        analysis = self._node({"op": "telemetry", "frames": telemetry_frames})
        ir = self.compile_vibe_prompt(original_prompt if original_prompt is not None else analysis["suggestedOriginalPrompt"], pid)
        ir.pop("ir_sha256")
        ir["origin"] = "authorized_telemetry_study"
        ir["analysis"] = analysis
        ir["provenance"] = {**ir["provenance"], **receipt, "source_type": "authorized_motion_samples"}
        ir["note"] = "Motion measurements inform a generic starter or an independent user prompt, not fitted source physics. " + ir["note"]
        return self._finalize(ir)

    def reverse_engineer_authorized_source(
        self, project_id: str, source_dir: Path,
        authorization: AuthorizationReceipt | None = None, *, original_prompt: str,
    ) -> dict[str, Any]:
        """Inventory Python structure statically; never copy identifiers or function bodies."""
        pid = _project_id(project_id)
        if authorization is None:
            raise PermissionError("Code Trust Gate: source requires explicit authorization.")
        manifest, sources = _bounded_source(source_dir)
        receipt = authorization.validate(manifest)
        counts = {"files": len(sources), "classes": 0, "functions": 0, "conditionals": 0, "loops": 0}
        for data in sources:
            try:
                tree = ast.parse(data)
            except (SyntaxError, UnicodeError, RecursionError, ValueError) as exc:
                raise ValueError("Invalid Python source supplied.") from exc
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    counts["classes"] += 1
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    counts["functions"] += 1
                elif isinstance(node, ast.If):
                    counts["conditionals"] += 1
                elif isinstance(node, (ast.For, ast.AsyncFor, ast.While)):
                    counts["loops"] += 1
        ir = self.compile_vibe_prompt(original_prompt, pid)
        ir.pop("ir_sha256")
        ir["origin"] = "authorized_static_study"
        ir["analysis"] = counts
        ir["provenance"] = {**ir["provenance"], **receipt, "source_type": "authorized_python_ast"}
        ir["note"] = "Static structural inventory only; source code was not executed or ported. " + ir["note"]
        return self._finalize(ir)

    def build_all_targets(self, ir: dict[str, Any]) -> dict[str, Path]:
        """Export the real offline web runtime and its headless Node/Python entrypoints.

        Native Godot/Rust/WebGPU targets are intentionally not claimed by this adapter.
        A validated IR digest and a successful runtime playtest are required before export.
        """
        if ir.get("schema") != "dreamco.gametitan.unified_ir.v1":
            raise ValueError("Unsupported IR schema.")
        pid = _project_id(ir["project_id"])
        expected = ir.get("ir_sha256")
        clean = {key: value for key, value in ir.items() if key != "ir_sha256"}
        if expected != sha256(canonical_json(clean)):
            raise ValueError("IR integrity mismatch.")
        validate_game_ir(ir)
        built = self._node({"op": "export", "world": ir["world"]})
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        output = self.workspace_dir / pid
        # Never overwrite an existing project or follow an output symlink.
        output.mkdir(exist_ok=False)
        try:
            artifacts = {
                "ir_json": output / "unified_ir.json",
                "web_bundle": output / "index.html",
                "headless_node": output / "headless_playtest.mjs",
                "python_runtime": output / "headless_sim.py",
            }
            artifacts["ir_json"].write_bytes(canonical_json(ir) + b"\n")
            artifacts["web_bundle"].write_text(built["html"], encoding="utf-8")
            artifacts["headless_node"].write_text(HEADLESS_SCRIPT, encoding="utf-8")
            artifacts["python_runtime"].write_text(
                "import pathlib, subprocess, sys\n"
                "raise SystemExit(subprocess.call(['node', str(pathlib.Path(__file__).with_name('headless_playtest.mjs'))]))\n",
                encoding="utf-8",
            )
            for name in RUNTIME_FILES:
                shutil.copyfile(ROOT / "website" / name, output / name)
            return artifacts
        except BaseException:
            shutil.rmtree(output)
            raise
