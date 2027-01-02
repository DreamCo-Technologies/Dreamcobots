# Buddy Vibe Coding & Multi-Domain Prototyping Engine

The local-first builder scaffolds five domains: software, 3D prototypes,
hardware invention planning, video games, and simulation-only robotics.

## Use

\`\`\`python
from buddy_os.builders.vibe_engine import BuddyVibeEngine, VibeBuildRequest

artifact = BuddyVibeEngine().build(VibeBuildRequest(
    project_name="Sensor Dashboard",
    domain="software",
    vibe_prompt="A local dashboard for simulated sensor readings",
    constraints=["offline-first"],
))
print(artifact.workspace_path, artifact.evidence_sha256)
\`\`\`

## Verification boundaries

- SHA-256 evidence records the generated file bytes and detects later changes
  when recomputed. It is not a digital signature or proof of authorship.
- Scaffolding does not mean external compilers or CAD tools were run.
- Software requires installing its declared dependencies before pytest.
- CAD requires OpenSCAD and geometry validation before an STL is accepted.
- Hardware output is a planning BOM, not a schematic, netlist, ERC result,
  electrically safe design, or patentability opinion.
- Godot projects require a compatible Godot 4 installation and headless load.
- Robotics output is simulation-only and must not directly control physical
  hardware without independent hazard analysis and safety validation.
- Generated code is not executed by the engine. Human approval is required
  before deployment, purchasing, fabrication, publishing, or hardware actuation.

The engine uses Python's standard library for generation and does not call paid
APIs. Toolchain installation, runner usage, storage, and compute may still incur
costs depending on the environment.


## Local dashboard and ZIP export

Install the optional local API dependencies, then start the loopback dashboard:

```bash
python -m pip install fastapi uvicorn httpx pytest
PYTHONPATH=. uvicorn buddy_os.server.app:app --reload --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`. The Vibe Coding Studio sends project requests to
`POST /api/vibe/build` and displays a **Download Project .ZIP Bundle** link
when scaffolding succeeds. The response includes a download URL in this form:

```text
/api/vibe/download/{domain}/{project_slug}
```

The archive is assembled in memory. Export validates the domain and project
slug, checks resolved-path containment, rejects symlinks, excludes common
credential/key files, and enforces file-count and uncompressed-size limits.
Project folders are local workspaces; do not place secrets in them.

Run the focused tests with:

```bash
PYTHONPATH=. pytest tests/test_vibe_engine.py tests/test_server_api.py -v
```

The dashboard also exposes:
- `GET /api/health`: local API and existing fleet-manifest availability (not a production certification).
- `POST /api/missions/dispatch`: routes to a policy-allowed bot through
  `buddy.fleet_runtime.FleetExecutor`. It accepts only `read_only` or
  `sandbox` action levels, disables live model calls, and refuses a division
  when no runnable bot is available.
- `GET /api/receipts`: reads the local SQLite execution receipt ledger.

Mission dispatch reuses the existing governed fleet runtime; it does not
create a second dispatcher or use an untrusted pickle router. Receipts store
task identity, status, latency, output digest, and runtime evidence reference,
not raw task context or credentials. Their SHA-256 digest is integrity
evidence, not a digital signature. A successful sandbox run is not a live
external action or production certification.


## Business role compilation

The local Vibe Studio dashboard also exposes the Business Knowledge & Task-to-App Factory. Owner-supplied business graph context and role/task definitions are mapped against the canonical O*NET and MasterBot indexes. The server creates one local Vibe project per role, copies the project files and build evidence into the business bundle, and re-signs the complete manifest. The bundle publisher accepts only a signed receipt and a private GitHub target.

All Vibe outputs remain starter scaffolds with `SCAFFOLDED_NOT_EXTERNALLY_VERIFIED` status. The engine does not run generated code, send external messages, make payments, or actuate robots. Robotics projects are simulation/prototype scaffolds only.


## Local installation

Install the declared API, multipart upload, server, and test dependencies:
```bash
python -m pip install -r requirements-vibe-studio.txt
uvicorn buddy_os.server.app:app --host 127.0.0.1 --port 8000
```

Keep the dashboard bound to localhost unless it is placed behind your authenticated gateway. Configure the business-factory, publisher-approval, build-signing, and GitHub credentials in the server's secret manager; never place these values in source control.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/advisory/multi_domain_advisory_engine.py](buddy/advisory/multi_domain_advisory_engine.py)
- [shared/buddy-role-engine-contract.ts](shared/buddy-role-engine-contract.ts)
- [tools/buddy_bootcamp_engine.py](tools/buddy_bootcamp_engine.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_multi_domain_advisory_engine.py](tests/test_multi_domain_advisory_engine.py)
