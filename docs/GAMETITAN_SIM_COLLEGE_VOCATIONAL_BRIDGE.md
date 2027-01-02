# GameTitan Sim College vocational bridge and creator props

This is a local-first implementation for the GameTitan/Sim College project.
It uses the existing DreamSkill job simulation, not a second imitation runtime.

## What's exercised

- Offline CSV, TSV, TXT and JSON row import with source version, digest, attribution,
  occupation/task/tool identities and explicit coverage gaps.
- Official [O*NET release 31.0](https://www.onetcenter.org/dictionary/31.0/csv/occupation_data.html):
  1,016 O*NET-SOC occupations, 18,838 task statements and 31,821 software-skill
  associations in the pinned source bytes.
- Archived [O*NET 30.2 Tools Used](https://www.onetcenter.org/dictionary/30.2/text/tools_used.html):
  41,662 equipment associations, 18,609 distinct historical equipment references,
  902 occupations covered by exact code. The 30.3 release discontinued this file;
  the archive remains separate from the 31.0 reference catalog, not current equipment certification.
- Official [BLS 2025–35 projections Table 1.2](https://www.bls.gov/emp/tables/occupational-projections-and-characteristics.htm):
  831 detailed records with 281 summary rows excluded. These use base SOC codes;
  do not add them to the O*NET count and call the sum unique occupations.
- 58 canonical authored DreamSkill exercises; 12 verified narrow links from O*NET
  occupations to those existing exercises. The occupation records without links
  are an authoring queue, not automatically generated full courses.
- Shared virtual safety orientation, authenticated local practice operation, scoring
  and virtual wallet, visible evidence receipts for human, AI, robotics and software
  agent role labels. A role label is not proof of model learning or physical
  hardware operation.
- 125 original low-poly visual props across seven categories; 625 GLB/PNG/OBJ/SVG/Godot
  files, plus project and catalog. GLBs include indexed geometry, normals, UVs,
  vertex tint, metallic/roughness material and the same embedded RGBA texture
  as the standalone PNG. The Godot project uses the actual meshes. Static building
  collision is a solid bounding box, not a modeled interior.
- Authorized local browser and API for catalog generation, verified individual
  downloads and a complete project ZIP. No public credentials, deployment or
  publication of the local pack.

## Run offline

Place explicitly obtained official CSV files in a local directory:
`occupation_data.csv`, `task_statements.csv`, `software_skills.csv`, all from
[O*NET 31.0](https://www.onetcenter.org/dl_files/database/db_31_0_csv/).
Add `tools_used_30_2.txt` downloaded from the [last official tools archive](https://www.onetcenter.org/dl_files/database/db_30_2_text/Tools%20Used.txt) to track historical physical equipment. The importer checks the precise file digest and verifies every occupation code against the current pinned source.
The pinned BLS workbook is [occupation.xlsx](https://www.bls.gov/emp/ind-occ-matrix/occupation.xlsx)
(2025–35 release; if the current URL serves a newer edition, its hash will not
match and a reviewed new pin is required). The optional `--bls-workbook` parameter
reproduces the pinned normalized CSV with Python standard library only.

```sh
python -m scripts.import_onet_ooh_catalog --pinned-directory data/onet_ooh --bls-workbook data/onet_ooh/occupation.xlsx --output /tmp/sim-college-catalog.json
python -m scripts.generate_massive_asset_library /tmp/dreamco-creator-props
```

Alternatively, supply `--sources` with an explicit JSON array of source descriptors
(kind, path, release, source_url, sha256). Supported kinds: occupations, tasks,
software_skills, legacy_tools, bls_ooh. Caller-supplied hashes are labeled as
not independently verified. No invented fallback. A newer or different release
must be separately reviewed. The raw source is not bundled and not silently
admitted into training.

Set a locally generated private `GAMETITAN_BUILD_TOKEN` in the environment
(at least 32 characters). With the existing FastAPI, Uvicorn and Node runtime:

```sh
python -m buddy_os.server.sim_college_api --catalog /tmp/sim-college-catalog.json --asset-root /tmp/dreamco-creator-props
```

Open http://127.0.0.1:8766/ and enter your token. The dedicated local application
serves `buddy_os/server/local_templates/sim-college-labs.html`, deliberately outside the public Pages tree. Do not expose the port publicly; shared
customer tenant identity, authorization, throttling and deployment need separate
review. The local sessions are bounded and in memory. Download the evidence
receipt before closing a session. The digest is integrity evidence, not a
digital signature or training admission.

Source attribution: O*NET® database, U.S. Department of Labor, Employment and
Training Administration, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/);
DreamCo reformatted and independently linked course topics, without USDOL/ETA
endorsement. BLS source is the U.S. Bureau of Labor Statistics.
[OSHA Outreach](https://www.osha.gov/training/outreach) is separate from
virtual risk-awareness orientation. No OSHA card or professional license is awarded.

## Verification

```sh
python -m pytest -q tests/test_asset_foundry.py tests/test_sim_college_vocational_bridge.py
```

Implementation: `scripts/import_onet_ooh_catalog.py`,
`scripts/generate_massive_asset_library.py`,
`divisions/gaming_studio/world_college_sim.py`,
`divisions/gaming_studio/asset_foundry.py`,
`buddy_os/server/sim_college_api.py` and `buddy_os/server/local_templates/sim-college-labs.html`.
The tests exercise actual completed authored practice with all four role labels,
reject unapproved input and safety violations, verify pack files and fail closed
on tampered bytes.

## Remaining evidence / integration

This does not replace the browser Sim College/Open City work in PR #21230, nor
claim all occupations have authored practical labs, or every tool has its own
accurate 3D mesh. The official current source contains software associations;
archived physical tooling is an explicit optional input and is tracked separately. Individual occupations
and tools require authored interactive exercises, verified asset links and
subject-matter review rather than generic boxes with fake certification. Real
physics, career/city integration, high-resolution materials, closed-source
console exports, actual training weight changes and physical robot tests remain
separate evidence requirements. No protected commercial game assets are included.

The local asset coverage panel enumerates every imported occupation-reference
identity and every distinct tool/software record. It distinguishes partial visual
prop associations, name matches pending review, and missing authored assets.
It shows the denominator and supports pagination; the number of generated props
never implies the same number of complete working job simulators.

## World laws

The local civic simulation implements 21 choice-and-consequence exercises covering 20 legal topics. Four narrow official source references (Wisconsin and Illinois traffic rules, and two federal OSHA standards) are separated from fictional game rules. All 50 state codes, D.C., federal, and fictional jurisdiction records list 20 legal topics and missing source/review coverage. They do not claim the whole law corpus or issue legal judgments, licenses, fines or advice. The implementation and tests are `divisions/gaming_studio/world_law_sim.py` and `tests/test_world_law_sim.py`.

## Custom NPC players

The local NPC editor supports eight independent 0–100 personality sliders.
The deterministic runtime selects activities using those traits, needs,
availability and relationships; greets, chats, helping, disagreement, apologies
and encouragement modify fictional relationship trust and recent memory.
The bounded NPC state is local and ephemeral. There is no real-person profiling,
physical robot operation or evidence of model training in this simulation.
Implementation: `divisions/gaming_studio/npc_personality.py`; tests:
`tests/test_npc_personality.py`.

For reproducible local runtime checks with the full pinned data, use the explicit
browser verification script (requires the separately installed Playwright and
Chromium; the Python package is pinned in `requirements-tools.txt`) and Godot probe (requires Godot 4). These are not silently skipped:

```sh
python -m pip install playwright==1.62.0
python -m scripts.verify_sim_college_browser --catalog /tmp/sim-college-catalog.json
cp scripts/verify_sim_college_godot.gd /tmp/dreamco-creator-props/check_assets.gd
godot4 --headless --editor --path /tmp/dreamco-creator-props --import
godot4 --headless --path /tmp/dreamco-creator-props --script res://check_assets.gd
```

The separate full Open City game world still requires integration review against
the existing owner-approved Sim College/Open City pull requests. Neither the
local practice panel, source coverage catalog, nor an exported mesh proves a
complete 3D city simulation or full-world legal coverage.

The existing `GameTitan Offline Studio Core` workflow runs the focused local
fixture contracts for the occupational importer, NPCs, civic scenarios and
asset integrity, plus the existing vocational playback suite. It has one
read-only job and no duplicate workflow. The full pinned real-data browser
probe and Godot runtime import remain explicit separate local verification
commands (not silently counted as hosted passes).
