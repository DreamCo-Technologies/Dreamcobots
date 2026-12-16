# Language Arena reference kernels

The Arena catalog now has deterministic Python reference kernels for all eight previously specification-only challenge families:

| Challenge | Reference function |
|---|---|
| VC-LOG-001 | `normalize_event_lines` |
| RE-AST-001 | `extract_python_ast_graph` (Python AST only) |
| VC-JSON-001 | `parse_concatenated_json` |
| VC-LEX-001 | `lex_source` |
| VC-SQL-001 | `update_sqlite_fts` |
| RE-SCHEMA-001 | `infer_binary_schema` |
| VC-CONC-001 | `deterministic_map_reduce` |
| RE-CSV-001 | `reconstruct_delimited_exports` |

These are bounded local correctness oracles. They do not prove the challenge is implemented in C, Rust, and Swift, do not meet the catalog's large-scale performance targets, and do not execute untrusted submissions. The eight catalog records intentionally remain `spec_only` with `four_language_execution_status=NOT_IMPLEMENTED`.

Only RE-BIN-001 and VC-INDEX-001 remain marked as four-language implemented. A challenge may move to implemented only after all four language submissions are pinned, pass identical correctness and boundary fixtures inside the digest-addressed sandbox, and produce matching-environment evidence with resource measurements.

Run locally:

```bash
python -m pytest -q tests/test_arena_reference_challenges.py
python scripts/validate_language_arena_catalog.py
```

The SQLite FTS reference test skips explicitly if the local SQLite build lacks FTS5. Missing RSS measurements remain unavailable, not zero. The reference kernels are not training-approved data; any arena winner still requires separate provenance, licensing, privacy, clean-room, and training approval.


## VC-LOG-001 timestamp and duplicate rules

The Python reference now matches the Swift-side bounded timestamp rule: every accepted timestamp must be a real UTC calendar time in exact `YYYY-MM-DDTHH:MM:SS.ffffffZ` form. Offsets, missing fractional seconds, variable precision, and impossible calendar dates are rejected as malformed input. This fixed-width UTC representation makes timestamp string ordering chronological.

For duplicate event IDs, the greatest timestamp wins. If two records for the same ID have the same timestamp, each runtime serializes the normalized record as canonical JSON with sorted keys and compact separators, then selects the lexicographically greatest canonical serialization. This makes the winner independent of input order across Python, C, Rust, and Swift. The output ordering remains timestamp then event ID.
