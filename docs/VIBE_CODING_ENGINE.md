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
