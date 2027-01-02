# freeCodeCamp GitHub curriculum ingestion

This integration is intentionally separate from the existing freeCodeCamp public-channel metadata catalog. It reads a **local, clean Git checkout** of the official source repository; it does not crawl `freecodecamp.org`, download video/audio, fetch transcripts, or follow third-party links.

## Scope and safeguards

- Default source scope: `curriculum/challenges/` only.
- Allowed file formats: UTF-8 Markdown, MDX, and JSON.
- Images, media, asset directories, binary files, paths outside the scope, and files carrying conflicting SPDX identifiers are excluded.
- The tool pins the exact Git HEAD commit and records each source path and SHA-256 digest.
- A verified BSD-3-Clause root license is a preliminary eligibility check, not proof that every file or contribution has identical rights. The tool's report explicitly preserves this limitation.
- Exported records are **not training-eligible by default**. Model-training eligibility requires a separate human-reviewed JSON approval receipt bound to the exact commit, license identifier, path scope, and explicit `training_use: true`.
- The receipt is an internal authorization record, not a substitute for legal review or any upstream license obligations. Preserve copyright/license notices and required disclaimers in redistributed derivatives; do not imply freeCodeCamp endorsement or use its marks in a confusing way.

## Usage

Clone or update the upstream repository using Git, inspect its license and commit, then run:

```bash
git clone https://github.com/freeCodeCamp/freeCodeCamp.git /tmp/freecodecamp
git -C /tmp/freecodecamp checkout <reviewed-commit>
python tools/ingest_freecodecamp_github_curriculum.py \
  --repo /tmp/freecodecamp \
  --output artifacts/freecodecamp-curriculum.jsonl \
  --manifest artifacts/freecodecamp-curriculum.manifest.json
```

This produces provenance-bearing JSONL for review. The manifest reports `training_eligible: false`.

Only after a designated rights reviewer approves the exact commit and scope should an approval receipt be created outside the source repository and passed with `--approval-receipt`. Required fields:

```json
{
  "approval_id": "internal-review-id",
  "approved_by": "authorized-reviewer",
  "approved_at": "2026-12-03T00:00:00Z",
  "source_commit": "exact-40-character-upstream-commit",
  "license_id": "BSD-3-Clause",
  "scope_prefix": "curriculum/challenges",
  "training_use": true
}
```

A stale receipt, mismatched commit, mismatched scope, missing field, or non-BSD license fails closed. Do not commit approval receipts, source-derived JSONL, credentials, or temporary upstream checkouts.

## Tests

```bash
python -m unittest tests.test_freecodecamp_github_curriculum_ingest -v
```

The parser deliberately does not execute extracted challenge code or tests. Execution belongs in a separately permissioned, network-disabled sandbox with resource limits and reviewed dependency pins. Passing this parser is provenance/export evidence only—not training, mastery, legal clearance, or production readiness.


## Reuse the existing DreamCo clean-room gate

Do not create a second similarity implementation. The repository already has
`stages/02_clean_room_synth/clean_room.py`. After producing a review-only
export, pass its source text to that existing gate when checking a newly
authored DreamCo guide:

```python
import importlib.util
from pathlib import Path

module_path = Path("stages/02_clean_room_synth/clean_room.py")
spec = importlib.util.spec_from_file_location("dreamco_clean_room", module_path)
clean_room = importlib.util.module_from_spec(spec)
spec.loader.exec_module(clean_room)

result = clean_room.clean_room_gate(original_dreamco_guide, source_reference_texts)
if not result["accepted"]:
    raise SystemExit("Clean-room similarity/contract gate rejected this guide")
if result["requires_human_rights_review"]:
    route_to_human_rights_review(result)
```

The n-gram Jaccard score is a triage heuristic, not proof of originality,
non-infringement, or legal clearance. Keep the original source text in a
restricted review workspace; do not commit it or place it in public artifacts.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/ingest_freecodecamp_github_curriculum.py](tools/ingest_freecodecamp_github_curriculum.py)
- [tools/bootcamp/freecodecamp_github_ingest.py](tools/bootcamp/freecodecamp_github_ingest.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
