# Markdown-to-Capability Compiler

## Purpose

Connect the existing Markdown implementation audit, shared builder, canonical 65-MasterBot registry, capability contracts, mastery orchestrator and Bootcamp without creating a second registry or runtime.

Only explicit dreamco-capability-json fenced blocks are interpreted. Ordinary prose, historical notes and TODOs are not executable instructions. Documentation examples must set `example: true`; these blocks are counted and ignored, never emitted as candidates.

## Source format

Add a JSON block to a reviewed Markdown specification:

~~~dreamco-capability-json
{
  "example": true,
  "capabilityId": "dreamdata.csv.normalizer",
  "ownerDivision": "DreamData",
  "version": "1.0.0",
  "contract": {
    "inputs": [{"name": "rows", "type": "array"}],
    "outputs": [{"name": "normalized", "type": "array"}]
  },
  "permissions": ["filesystem.read_candidate"],
  "evidence": [],
  "implementation": {
    "files": {
      "src/normalizer.py": "def normalize(rows):\\n    return rows\\n",
      "tests/test_normalizer.py": "def test_normalize():\\n    assert True\\n"
    }
  }
}
~~~

The block uses the existing capability registry's identity, contract, permissions and evidence fields. Remove the example flag only when turning a reviewed example into a real capability specification. The owner must exactly match one canonical MasterBot name. Cross-domain work references collaborators rather than creating duplicate owners.

## Commands

Audit all Git-tracked Markdown without writing candidate files:

~~~bash
python tools/markdown_capability_compiler.py
~~~

Write new reviewable candidate bundles (never overwrite an existing candidate):

~~~bash
python tools/markdown_capability_compiler.py --write --output-dir build/capability-candidates
~~~

## Status and safety boundaries

- A specification without both source and test files remains specification_only.
- A bundle with source and test files becomes candidate_ready_for_isolated_execution; this is not a test pass.
- Generated files are written only beneath the requested repository-local output directory, in a capability-specific folder.
- Existing candidates are never overwritten.
- Generated code is never imported or executed by the compiler.
- The compiler does not modify canonical source files, secrets, workflows, model weights or production configuration.
- Mastery, production readiness, execution and release authorization remain false.

## Integration sequence

1. Markdown audit discovers actionable requirements and checks referenced paths.
2. Compiler recognizes explicit structured capability blocks and validates canonical ownership/contracts.
3. Shared builder creates reviewable candidate bundles, not direct production edits.
4. An isolated runner executes approved candidates with network disabled and resource limits.
5. Mastery orchestrator links candidate IDs to lane-specific tests and benchmark adapters.
6. Bootcamp uses benchmark gaps for study/remediation and requires independent holdout, transfer and regression evidence.
7. Release validation checks dataset/model rights, provenance, secrets, dependencies and SBOM before human-approved release.

## Current boundary

This increment supplies the structured parser, canonical registry validation, candidate bundle writer and focused tests. It does not claim that the isolated executor, 65 lane-specific runners, independent benchmark adapters, or release attestations are complete.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/builder/markdown_capability_compiler.py](buddy/builder/markdown_capability_compiler.py)
- [tools/markdown_capability_compiler.py](tools/markdown_capability_compiler.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_markdown_capability_compiler.py](tests/test_markdown_capability_compiler.py)
