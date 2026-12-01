"""Loopback-friendly local API and dashboard for Buddy's Vibe Coding Studio.

The API only scaffolds projects and exports their generated files. It does not
execute generated code, dispatch production missions, or certify designs.
"""
from __future__ import annotations

from dataclasses import asdict
from io import BytesIO
from pathlib import Path
import re
import zipfile

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel, Field

from buddy_os.builders.vibe_engine import BuddyVibeEngine, DOMAINS, VibeBuildRequest

app = FastAPI(
    title="DreamCo Buddy OS — Local Vibe Coding Studio",
    description="Local project scaffolding and safe ZIP export API.",
    version="1.2.0",
)

BUILDS_ROOT = Path("workspace/builds")
MAX_ARCHIVE_FILES = 1000
MAX_ARCHIVE_BYTES = 50 * 1024 * 1024
PUBLIC_SLUG_RE = re.compile(r"^[a-z0-9_]{1,64}$")
SECRET_NAMES = {".git", ".aws", ".ssh", "id_rsa", "id_ed25519"}


class VibeBuildPayload(BaseModel):
    project_name: str = Field(min_length=1, max_length=120)
    domain: str
    vibe_prompt: str = Field(min_length=1, max_length=8000)
    constraints: list[str] = Field(default_factory=list, max_length=40)


def _public_slug(filesystem_slug: str) -> str:
    return filesystem_slug.replace("-", "_")


def _filesystem_slug(project_slug: str) -> str:
    if not PUBLIC_SLUG_RE.fullmatch(project_slug):
        raise HTTPException(status_code=400, detail="Invalid project identifier.")
    return project_slug.replace("_", "-")


def _is_sensitive_path(path: Path) -> bool:
    for part in path.parts:
        lowered = part.lower()
        if lowered in SECRET_NAMES or lowered.startswith(".env"):
            return True
        if lowered.endswith((".pem", ".key", ".p12", ".pfx")):
            return True
        if "credential" in lowered or "secret" in lowered:
            return True
    return False


@app.get("/api/health")
def get_system_health() -> dict[str, str]:
    return {"status": "LOCAL_API_READY", "service": "buddy-vibe-studio"}


@app.post("/api/vibe/build")
def run_vibe_builder(payload: VibeBuildPayload) -> dict:
    if payload.domain not in DOMAINS:
        raise HTTPException(status_code=400, detail="Unsupported project domain.")
    engine = BuddyVibeEngine(output_root=BUILDS_ROOT)
    try:
        request = VibeBuildRequest(
            project_name=payload.project_name,
            domain=payload.domain,
            vibe_prompt=payload.vibe_prompt,
            constraints=payload.constraints,
        )
        artifact = engine.build(request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    result = asdict(artifact)
    slug = _public_slug(Path(artifact.workspace_path).name)
    result["project_slug"] = slug
    result["download_url"] = f"/api/vibe/download/{payload.domain}/{slug}"
    return result


@app.get("/api/vibe/download/{domain}/{project_slug}")
def download_vibe_bundle(domain: str, project_slug: str) -> StreamingResponse:
    if domain not in DOMAINS:
        raise HTTPException(status_code=400, detail="Unsupported project domain.")
    filesystem_slug = _filesystem_slug(project_slug)
    builds_root = BUILDS_ROOT.resolve()
    candidate = BUILDS_ROOT / domain / filesystem_slug

    if candidate.is_symlink():
        raise HTTPException(status_code=400, detail="Project workspace cannot be a symlink.")
    try:
        project_dir = candidate.resolve(strict=True)
        project_dir.relative_to(builds_root)
    except (FileNotFoundError, ValueError):
        raise HTTPException(status_code=404, detail="Generated project workspace not found.")
    if not project_dir.is_dir():
        raise HTTPException(status_code=404, detail="Generated project workspace not found.")

    files = []
    total_bytes = 0
    for path in sorted(project_dir.rglob("*")):
        if path.is_symlink():
            raise HTTPException(status_code=400, detail="Project contains a symlink; export refused.")
        if not path.is_file() or _is_sensitive_path(path.relative_to(project_dir)):
            continue
        try:
            resolved = path.resolve(strict=True)
            relative = resolved.relative_to(project_dir)
        except (FileNotFoundError, ValueError):
            raise HTTPException(status_code=400, detail="Project contains an unsafe file path.")
        size = resolved.stat().st_size
        total_bytes += size
        files.append((resolved, relative.as_posix()))
        if len(files) > MAX_ARCHIVE_FILES or total_bytes > MAX_ARCHIVE_BYTES:
            raise HTTPException(status_code=413, detail="Project exceeds ZIP export limits.")

    if not files:
        raise HTTPException(status_code=404, detail="No exportable project files were found.")

    archive = BytesIO()
    with zipfile.ZipFile(archive, mode="w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for source, relative_name in files:
            # Re-check immediately before reading to fail closed on changed paths.
            if source.is_symlink():
                raise HTTPException(status_code=400, detail="Project contains an unsafe symlink.")
            bundle.writestr(f"{project_slug}/{relative_name}", source.read_bytes())

    filename = f"{domain}_{project_slug}.zip"
    return StreamingResponse(
        iter([archive.getvalue()]),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/", response_class=HTMLResponse)
def dashboard_ui() -> str:
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DreamCo Buddy OS — Vibe Coding Studio</title>
<style>
:root{color-scheme:dark}body{font:16px system-ui;background:#0b1020;color:#e5edf8;margin:0;padding:24px}
main{max-width:900px;margin:auto}.panel{background:#151f33;border:1px solid #2b3b57;border-radius:12px;padding:22px}
label{display:block;margin:14px 0 6px}input,select,textarea,button,.download{box-sizing:border-box;width:100%;padding:12px;border-radius:7px;border:1px solid #40516d;background:#0c1527;color:#fff}
button{margin-top:16px;background:#087fbd;border:0;font-weight:700;cursor:pointer}.download{display:none;margin-top:12px;text-align:center;text-decoration:none;background:#087a58;border:0}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#080d18;padding:14px;border-radius:8px}
small{color:#aabbd2}
</style></head>
<body><main><h1>DreamCo Buddy OS Command Center</h1>
<p><small>Local-first Vibe Coding &amp; Multi-Domain Prototype Studio</small></p>
<section class="panel"><h2>Create a project</h2>
<label for="project">Project name</label><input id="project" maxlength="120" value="Autonomous Rover Controller">
<label for="domain">Target domain</label><select id="domain">
<option value="software">Software / FastAPI</option><option value="3d_prototype">3D / CAD prototype</option>
<option value="hardware_invention">Hardware invention</option><option value="video_game">Video game / Godot</option>
<option value="robotics">Robotics / simulation-only</option></select>
<label for="prompt">Describe what Buddy should build</label><textarea id="prompt" rows="4" maxlength="8000">Dual-motor ESP32-S3 telemetry board with invention disclosure</textarea>
<button id="build">Generate project</button><a id="download" class="download" download>Download Project .ZIP Bundle</a>
<pre id="output" aria-live="polite">Ready to scaffold a project.</pre>
<p><small>Generated files are starter artifacts. Download integrity does not certify software, hardware, CAD, game, or robotics safety.</small></p>
</section></main>
<script>
const buildButton=document.getElementById('build'),downloadButton=document.getElementById('download'),output=document.getElementById('output');
buildButton.addEventListener('click',async()=>{downloadButton.style.display='none';buildButton.disabled=true;output.textContent='Generating...';
try{const response=await fetch('/api/vibe/build',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({project_name:document.getElementById('project').value,domain:document.getElementById('domain').value,vibe_prompt:document.getElementById('prompt').value})});
const data=await response.json();if(!response.ok)throw new Error(data.detail||'Project generation failed');output.textContent=JSON.stringify(data,null,2);downloadButton.href=data.download_url;downloadButton.style.display='block';
}catch(error){output.textContent='Error: '+error.message;}finally{buildButton.disabled=false;}});
</script></body></html>"""
