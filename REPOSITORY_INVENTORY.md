# Repository Inventory

**Generated:** 2026-12-16  
**Repository:** [DreamCo-Technologies/Dreamcobots](https://github.com/DreamCo-Technologies/Dreamcobots)  
**Inventory source:** live Git tree at `main`, commit `9c1edaef7551d3257d1e13006f20570114b9381c`.

## Verified Git tree totals

| Measure | Verified value |
|---|---:|
| Recursive tree entries | 8,209 |
| Tracked files (blob entries) | 7,597 |
| Directories (tree entries) | 612 |
| Total tracked blob bytes | 226,171,201 |
| Recursive tree truncated | No |
| GitHub Actions workflow YAML files | 309 |
| App_bots JSON specifications | 57 |
| Tests under `tests/` | 896 |
| Documentation files under `docs/` | 541 |
| Files under `attached_assets/` | 153 |

The user's ZIP metadata reports 8,210 entries, 38,015,066 compressed bytes, and 226,171,201 uncompressed bytes. The live Git tree has 8,209 entries; the additional ZIP entry is consistent with the archive's top-level root directory. The uncompressed byte total matches the sum of live tracked blob sizes exactly. This is a useful consistency check, but it does **not** prove the unavailable ZIP is byte-for-byte identical.

## Deterministic tree manifest fingerprint

The manifest was constructed from every entry returned by GitHub's recursive Git Trees API for the commit above.

- Sort entries by Unicode code-point order of `path`.
- Serialize each entry as one UTF-8 JSON Lines record: `[path, type, mode, size_or_0, sha_or_empty]`.
- Append one LF byte after every record.
- SHA-256 the resulting byte sequence.

| Measure | Value |
|---|---|
| Manifest bytes | 889,345 |
| Manifest SHA-256 | `2c800503d95c34fb124d3239ee02d55c85762409a04844f422cdee6fada52b97` |
| Source commit | `9c1edaef7551d3257d1e13006f20570114b9381c` |

This fingerprint covers Git tree metadata (path, entry type, mode, size, and Git object SHA). It is not the SHA-256 of the ZIP archive.

## Language and file-type breakdown

| Language / file family | Files |
|---|---:|
| Python | 2,011 |
| Markdown | 2,003 |
| JSON | 1,887 |
| YAML (`.yml` + `.yaml`) | 432 |
| HTML | 302 |
| JavaScript (`.js`, `.mjs`, `.cjs`) | 257 |
| TypeScript | 257 |
| TSX | 100 |
| CSS | 36 |
| SQL | 13 |
| Shell | 10 |
| Swift | 1 |
| Rust | 0 |
| C / C++ | 0 |

Additional tracked extension counts include 189 `.txt`, 15 `.jsonl`, 11 `.log`, 7 `.png`, 3 `.csv`, 2 `.npz`, and 2 `.tsv` files.

## Major subsystem inventory

Counts below are tracked files whose paths begin with the corresponding top-level directory.

| Top-level area | Files |
|---|---:|
| `bots/` | 1,126 |
| `tests/` | 896 |
| `config/` | 751 |
| `website/` | 686 |
| `study_packs/` | 624 |
| `docs/` | 541 |
| `tools/` | 478 |
| `buddy/` | 472 |
| `.github/` | 333 |
| `attached_assets/` | 153 |
| `buddy_os/` | 151 |
| `reports/` | 126 |
| `client/` | 123 |
| `data/` | 123 |
| `stages/` | 116 |
| `masterbots/` | 81 |
| `server/` | 81 |
| `media_studio/` | 71 |
| `scripts/` | 65 |
| `App_bots/` | 57 |
| `shared/` | 44 |
| `schemas/` | 37 |
| `benchmarks/` | 32 |
| `dreamco_platform/` | 32 |
| `eval/` | 28 |

Additional structural counts: 16 files under `.github/agents/`, one under `.github/skills/`, and one under `.githooks/`.

## Build and runtime manifest coverage

| Manifest / source family | Count |
|---|---:|
| `package.json` | 2 |
| `package-lock.json` | 1 |
| `pyproject.toml` | 1 |
| `Makefile` | 1 |
| `Dockerfile` | 3 |
| `Cargo.toml` | 0 |
| `Package.swift` | 0 |
| `docker-compose.yml` | 0 |
| `CMakeLists.txt` | 0 |

The tracked tree contains no `.rs`, C, or C++ source files; no Cargo manifest; and no Swift package manifest. It contains one `.swift` file. Consequently, Rust and C/C++ build/test claims cannot be made from this repository snapshot, and Swift package-level `swift build` / `swift test` are not currently defined by a tracked `Package.swift`.

The tracked tree contains 20 files across `.jsonl`, `.csv`, and `.npz` dataset-oriented formats. No committed `.db`, `.sqlite`, or `.sqlite3` files and no committed `.safetensors`, `.gguf`, `.pt`, `.pth`, `.bin`, or `.onnx` model-weight artifacts were found. This statement is limited to tracked Git files; it does not rule out external runtime databases, GitHub artifacts, or externally stored weights.

## 120-target model registry snapshot

The live registries contain 65 unique MasterBot IDs and 55 unique Domain Model IDs (120 total). Both registries specify a 54,342,144-parameter target and currently mark every row `SPECIFIED_NOT_TRAINED`.

The approved crosswalk records:
- 45 primary domain mappings;
- 10 collaborator mappings;
- 20 shared-platform MasterBots;
- zero unresolved MasterBot/domain mappings.

The production evidence ledger reports zero trained weight artifacts and zero production-ready divisions. Runtime connection evidence is empty, and the mastery progress ledger contains no model progress records. These are explicit readiness blockers, not inventory defects.

## Archive verification status

**ZIP verification pending.**

The requested `Dreamcobots-main.zip` was not available among current-conversation attachments or in the searchable Library. Therefore:
- ZIP SHA-256: **not computed**;
- ZIP CRC / corrupt-entry validation: **not performed**;
- ZIP path-traversal validation: **not performed**;
- file-by-file ZIP-to-Git comparison: **not performed**.

The live Git tree inventory above is independently retrieved and complete (`truncated=false`). The exact matching uncompressed byte total is recorded as corroborating metadata only.

## Scope and limitations

This report is a complete tracked-tree metadata inventory for the cited commit. It does not claim that every source file, dependency, API route, test, workflow, or Markdown requirement has been semantically inspected, built, or runtime-verified. Those activities remain separate engineering workstreams and must produce their own evidence.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_superbot_repository_inventory.py](tools/build_superbot_repository_inventory.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
