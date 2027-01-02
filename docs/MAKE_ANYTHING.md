# Make anything: how the makers work together

Page: `website/dream-maker.html`. State: repository-tested in Chromium. Not checked on a real phone, and not live until it is merged and published.

People choose what to make, then how: **vibe code it** (say it in words), **reverse engineer it** (study a file first), or **do both**.

| Maker | From words | From a file it may study | What can be downloaded |
|---|---|---|---|
| Game | Spatial 3D/4D and 17 local 2D rules activities | DreamCo games come back complete. Other game files give their engine, scenes, objects and controls | One HTML file, 3D model (GLB), design, code project |
| Simulation | Wildlife, illness, orbit, throwing, shop, hustle, traffic | DreamCo simulations | One HTML file |
| Song | Any of the built-in styles, plus an approved voice | Speed, key and energy of a recording | WAV, separate parts |
| Movie | A script, one scene a line | Pace, brightness and look of a video | Video up to 4K |
| Ad | Only the facts the person typed | Same as movie | Video up to 4K |
| Hustle | Example numbers for 13 kinds of work | Price, cost and weekly sales from a CSV | Plan |
| Invention | Parts, tools, steps, weight, battery time, cost to check | Size and parts of an STL, OBJ or GLB file | Plan, parts list, GLB, STL of the body |
| Lesson | Teacher's words, voice, picture, questions and games | Notes in a text file | One HTML file for students |

Results move between makers: a song becomes a game's soundtrack, a game becomes a trailer or a lesson activity, an invention becomes an ad or a hustle, and a hustle becomes a simulation or a booking page.

## What 4D means here

1. Worlds can have a fourth direction. Walls, enemies and platforms exist in some layers and not others. Each layer has a solid wall, so the only way across is through the fourth direction.
2. Time is a direction people can slide: rewind in games, a time slider in simulations, and building order in inventions.

## Rules that must stay true

- Every game is won once by a robot player using the same rules as a person. If it cannot win, the game is not given out.
- A voice or picture is only used for what its owner agreed to. Other people need a name and how they said yes. Children's voices and pictures are refused.
- Anything with an AI-made voice says so on the picture.
- Studying a file never runs it, uploads it, or opens a lock. Tunes, pictures, words and code are not copied.
- Hustle numbers and part prices are examples to check, never promises.

## What it does not do

- It is not an AI model. A request outside the built-in kinds says so and offers the app builder, where a connected coding model can write it.
- It does not make new voice copies. That needs a connected voice model; see [the status page](VOICE_AND_IMAGE_STATUS.md).
- Its realism does not match Unreal Engine or Unity. It has no online multiplayer, console export or asset store.
- Inventions are first drafts. Nothing is tested for strength or safety.

## Compared with REA, an outside project

DreamCo does not use REA. This is how DreamCo's own code compares with what REA's page listed on 2026-12-31.

| Ability | DreamCo now |
|---|---|
| Electron and packed JavaScript, modules and messages | Yes, in the browser |
| .NET types, methods and libraries | Yes, in the browser |
| Native functions, callers, system calls and instructions | Yes, on the command line, for Linux and Windows programs, with the free Capstone library |
| C-like text from native code | Only when the person installs Ghidra. This path has not been run against a real Ghidra yet |
| Compare two versions | Yes, on the command line, for functions that still have names |
| Android apps, databases, web recordings, AI model files | Yes, from the earlier reader |
| Game packages | Godot and GameMaker lists; Unity, Unreal, NES and Game Boy are named |
| Mac native functions, firmware images, live desktop app recording | Not yet |

```bash
python -m reverse_engineer ./program --functions --i-am-allowed user_owned
python -m reverse_engineer ./program --function main --i-am-allowed user_owned
python -m reverse_engineer ./old --compare ./new --i-am-allowed user_owned
```

## Checks

`node --test tests/dream-maker.test.mjs` and `python -m pytest -q tests/test_reverse_engineer_deep.py`

## GameTitan genre compiler and authorized studies

The browser maker recognizes common racing, action-shooter and urban/open-world
genre references, but creates original prototypes rather than reproducing named
commercial games. The city mission mode uses a bounded street grid, original
buildings, passive pedestrians, mission pickups, a finish depot, and an arcade
walk/drive toggle. It shares the existing 3D/4D runtime, controls, renderer,
rewind, offline HTML export and robot playtest. An open-world request is **not**
a claim of world streaming or AAA production scope. Online multiplayer, full FPS
campaigns, native console packaging and unsupported genres remain identified
limitations; the maker labels the result a local prototype.

GameTitan's Python adapter at `divisions/gaming_studio/vibe_and_reverse_engine.py`
uses the same browser rules and the existing `validate_game_ir` graph budget,
rather than maintaining a second game implementation. Node is required for
compile, playtest and export. For example:

```python
from pathlib import Path
from divisions.gaming_studio.vibe_and_reverse_engine import VibeAndReverseEngine

engine = VibeAndReverseEngine(Path("workspace/local-games"))
ir = engine.compile_vibe_prompt("Create an original 4D city sandbox with 4 missions")
artifacts = engine.build_all_targets(ir)
```

Open the exported `index.html` offline (WebGL2), or run
`python headless_sim.py` within its directory for a headless playtest using Node.
The IR digest is deterministic and binds the graph, original world and analysis.
The exporter refuses a changed digest, failed playtest, unsafe project IDs,
or overwriting an existing output directory.

Allowed telemetry is a bounded JSON file with schema
`dreamco.gametitan.telemetry.v1`, containing a `frames` array with increasing
timestamps and per-frame entities (`id`, `type`, `pos`, `vel`).
The browser requires an owner, permission or license attestation before study.
The Python API requires an explicit `AuthorizationReceipt` bound to the
SHA-256 of the canonical frame JSON (or `source_manifest_sha256` for Python
source trees). This validates content binding, not legal ownership independently.
Telemetry reports observed motion, not definitive gravity, terminal speed or a
fully recovered control law. The reverse mode generates a generic original
starter based on observed roles and bounded movement speed, or accepts a
separate original prompt for hybrid creation. AST analysis is structural counts
only: source is never imported, run, or copied into a game. The static source
path requires a distinct original prompt. A rights claim alone is not a
verified commercial-use license.

`build_all_targets` exports runnable browser HTML and the same engine's
headless Node/Python entry point; it does **not** emit native Godot, Rust ECS,
WebGPU or console executables. Native engine adapters, authoritative online
multiplayer, huge streamed worlds, advanced vehicle physics, and independent
performance/production certification remain separate work.

Focused verification: `make test-gametitan` (Python IR contracts, Python
compiler and authorization tests, browser runtime/genre/router/export tests).

### Universal category catalog

The shared DreamWords catalog covers 53 recognized categories, including
all 24 requested genre/simulation families. The maker groups them by family
and lists missing systems before generation. The Python adapter reads the
same catalog; no separate, drifting table of genre rules is maintained.

- **Local playable (4):** the stated bounded game loop or simulation exists.
- **Local prototype (46):** a playable slice exists, but the listed additional
  mechanics must be implemented before claiming full genre support.
- **Custom required (3):** no honest built-in runtime exists for that genre;
  choose the custom coding route. No placeholder game is certified as that genre.

The engine includes ordered switch puzzles with a gated exit and sports target
challenges with stationary targets, scoring, 3D/4D controls and rewind.
Fifty categories have local mappings, including 17 distinct original 2D rules
activities: tile matching, deck duels, line boards, unit tactics, auto drafting,
tower defense, construction, factories, life management, branching stories,
inventory puzzles, turn-based fighting, clue voting, mini-game rounds, silent
visual rhythm (60–180 BPM), lane battles, and vehicle arena duels. They have
legal actions, state transitions, objectives and deterministic robot playtests.
Turn-based activities support undo; visual timing uses a fixed tick. The
browser preview uses accessible HTML controls, not a WebGL requirement.
The MOBA and vehicle arena slices are turn-based, not online matches or
continuous vehicle physics. Three categories remain custom-required:
MMO/social worlds, XR, and engineering digital twins.
A catalog match is not evidence of a completed native engine, spatial 3D/4D
for the 2D activities, XR device support, networked games, or hybrid genre
mechanics. Named commercial game recreations are not supported.

```python
from pathlib import Path
from divisions.gaming_studio.genre_matrix import UniversalGenreEngine

engine = UniversalGenreEngine(Path("workspace/local-games"))
for category in engine.list_supported_genres():
    print(category["id"], category["status"], category["missing"])
ir, artifacts = engine.build_genre_project(
    "Create an original 4D puzzle with 4 switches",
    explicit_genre="puzzle_logic",
)
```

The test matrix compiles every catalog example, robot-playtests each locally
mapped category, rejects unsupported explicit categories, verifies browser
routing, and runs several exported headless projects. New categories should
declare missing mechanics until they have executable behavior and tests.

### User-selected gameplay mechanics

Open **Build with the game parts you like** in Dream Maker, or ask Buddy to
build a game with your favorite parts. Name inspirations or describe the
mechanics you enjoy. The offline rules suggest generic options from all
recognized categories and from stated words such as driving or crafting.
A favorite title alone is never treated as evidence of a liked mechanic.
The user confirms or changes each rating (Avoid, Not selected, Nice to have,
Like, Favorite). No browsing history, account telemetry, or background
preference tracking is used. Ratings are session-only in the browser.

The design planner ranks user-confirmed parts, applies exclusions, chooses
the compatible local runtime with the largest total positive rating, and
lists cross-runtime or missing mechanics separately. It writes an original
design brief with a distinct title, characters, art, music, world and code.
A full hybrid requires custom implementation and per-mechanic tests.
The user can explicitly use the local preview only, or open the generic
design brief in the existing coding builder. Opening it does not
automatically invoke a coding model. Users can request 2D, 3D, or 4D; if only a 2D rules slice is available, the
plan explicitly reports the actual preview dimension and remaining work.
A local preview is never proof that every preferred mechanic works together.

The same rules are available to Python callers:

```python
from divisions.gaming_studio.genre_matrix import UniversalGenreEngine

engine = UniversalGenreEngine()
options = engine.suggest_game_parts("I like city missions and arcade driving")
# The user confirms the following ratings, not merely inferred suggestions.
ratings = [
    {"id": "city_missions", "rating": 3},
    {"id": "driving", "rating": 2},
    {"id": "vehicle_customization", "rating": 3},
    {"id": "online_play", "rating": -1},
]
plan = engine.plan_game_parts(ratings, dims=4)
# Explicitly choose the local slice; the full preference plan remains in the IR.
ir, artifacts = engine.build_preference_project(ratings, dims=4, preview_only=True)
```

The preference-plan API validates part IDs, rating bounds, duplicate entries,
and selection size; unsupported hybrids fail closed unless the caller
explicitly requests an available local preview. The preview IR records the
confirmed generic preferences and missing requirements under its integrity
digest. It does not retain the names of inspiration games or the raw prompt.
