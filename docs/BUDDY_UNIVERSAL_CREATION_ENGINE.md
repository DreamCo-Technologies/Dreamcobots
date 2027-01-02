# Buddy Universal Creation Engine

**Status:** Approved architecture and implementation foundation.

Buddy should provide one learning-aware creation system for games, simulations, prototypes, software, websites, business plans, franchise relationship models, commercials, music videos, films, courses and custom projects.

## Core loop

`Intent -> Learning/requirements -> Design -> Generate -> Test -> Review -> PR/Version -> Publish -> Measure -> Iterate`

Every project has a typed manifest and project-specific quality gates. Generation success is never treated as production readiness.

## Teacher and learning creation

Teachers can describe a learning goal and Buddy can produce curriculum, mechanics, world design, code, tests, assessments and a teacher dashboard. Teachers can create and customize their own courses and games without needing to be professional programmers.

Example:

`Teach fractions to 5th graders through a multiplayer city-building game.`

The platform should turn that intent into measurable learning objectives, lessons, gameplay, challenges and assessment evidence.

## Universal project types

- games and open-world simulations
- educational experiences
- software/apps/websites/APIs
- prototypes
- business plans
- franchise relationship models
- commercials and advertisements
- music videos
- films/video
- courses
- custom projects

## Multimodal creation and rights

Users can provide text, voice and images. Inputs can be user-created, owned, appropriately licensed, public-domain or generated. Asset provenance and permission evidence are part of the project contract. Unknown rights are blocked from publication. Voice/image likeness features require appropriate consent and policy controls.

## Ultimate game engine target

The engine is intended to scale toward large projects with streaming/chunked worlds, persistent state, NPC/agent simulation, multiplayer-ready architecture, physics abstractions, quests, inventories, economies, jobs, businesses, procedural generation, player-created towns/cities, construction and interior design, historical timelines, automated playtesting, load testing, security testing and rollback/versioning.

The Complex Game Capability Benchmark must demonstrate these capabilities progressively rather than assuming AAA-scale capability.

## 500-model NPC ecosystem

The 500-model council can specialize as NPC intelligence providers and as research/review agents. Runtime scaling should avoid requiring a heavyweight model instance for every NPC; shared inference, specialized policies, caching, distillation and deterministic game rules can provide scalable populations.

NPCs must be isolated by tenant/project and constrained by permissions, privacy boundaries, safety policy and game rules.

## Professional interoperability

The goal is for professional game developers and studios to be able to use Buddy alongside established engines and tools. Buddy should expose stable project manifests, reproducible builds, versioned generated code, asset pipelines, import/export boundaries and automated tests. The objective is interoperability and measurable quality, not an unsupported claim to replace every existing engine.

## Security

Security testing is authorization-first. The platform may orchestrate approved scanners and safe validation against explicitly authorized targets. It must not autonomously attack unrelated systems or expose credentials/secrets.

## Commercial and creative safeguards

Business and franchise outputs are planning artifacts and should not promise profitability. Commercial, music and film workflows must preserve rights/provenance metadata and require appropriate review before publication.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [shared/buddy-role-engine-contract.ts](shared/buddy-role-engine-contract.ts)
- [tools/buddy_bootcamp_engine.py](tools/buddy_bootcamp_engine.py)
- [tools/buddy_learning_income_engine.py](tools/buddy_learning_income_engine.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_learning_income_engine.py](tests/test_buddy_learning_income_engine.py)
