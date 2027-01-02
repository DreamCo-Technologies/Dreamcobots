# Make anything: how the makers work together

Page: `website/dream-maker.html`. State: repository-tested in Chromium. Not checked on a real phone, and not live until it is merged and published.

People choose what to make, then how: **vibe code it** (say it in words), **reverse engineer it** (study a file first), or **do both**.

| Maker | From words | From a file it may study | What can be downloaded |
|---|---|---|---|
| Game | 8 kinds, in 3D or 4D | DreamCo games come back complete. Other game files give their engine, scenes, objects and controls | One HTML file, 3D model (GLB), design, code project |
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

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/dream-maker.test.mjs](tests/dream-maker.test.mjs)
