# Specialist repository federation

## Source of truth

`config/specialist-repository-registry.json` is the central catalog for the 15 specialist repositories. It maps each repository to a stable `repo_*` asset ID, one unique capability ID, a domain, a manifest path, owner divisions from the canonical 47-division roster, and per-repository promotion gates. Evidence state is keyed by the stable asset ID; GitHub verification callbacks receive the repository slug.

The 14 existing non-media specialist repositories have operational-foundation PRs (`/pull/1`) that include a domain core, tests, CI workflow, integration contract, and richer `.dreamco/capability.json`. As of 2026-12-11, thirteen remain open; `dreamco-industrial-automation` PR #1 is merged and its registry status is `implemented`. Its lifecycle remains `discovered` and `runtime_verified` remains false: merging foundation code is not runtime verification. Separate manifest-only draft PRs (`/pull/2`) contain older `catalogued` stubs and must not be used as the canonical integration source; reconcile or close those duplicates only after the canonical PRs are reviewed. Media Studio is `catalogued` and `discovered`; its standalone GitHub repository has not yet been created. All 15 currently report `runtime_verified: false`.

## Lifecycle

Buddy remains the only orchestrator. Specialist repositories are registered as ordinary `DigitalAsset` entries for discovery, but their lifecycle is advanced through the specialist registry in `buddy_os/assets/digital_asset_registry.py`.

Allowed transitions are sequential:

1. `discovered`
2. `configured` — manifest schema evidence
3. `connected` — repository access evidence (or standalone-repository existence for Media Studio)
4. `authorized` — explicit human approval evidence
5. `healthy` — repository CI evidence
6. `sandbox-verified` — every repository-specific sandbox gate
7. `production-verified` — every repository-specific production gate, on the same immutable commit

A caller cannot skip states, change the pinned commit mid-promotion, or promote without all gates. Evidence records require an HTTPS source, full 40-character commit SHA, SHA-256 artifact digest, verifier identity, ISO-8601 verification time, and a passing result. Human approval evidence must explicitly include `approved: true`.

## External evidence verification

The registry intentionally has no permissive default verifier. A production caller must inject a trusted verifier that retrieves and verifies the referenced GitHub Actions artifacts/attestations and human approval record. Without that verifier, `record_evidence` fails closed. Unit tests use a test-only verifier to exercise lifecycle logic; that is not production evidence.

The registry validates evidence again when loading persisted state and at each lifecycle transition. Persisted JSON alone cannot promote a repository.

## Generate review templates for the 14 specialist repositories

From the Dreamcobots root:

```bash
python tools/generate_specialist_manifests.py --output-dir build/specialist-manifests
```

This writes reviewable `.dreamco/capability.json` templates for the 14 non-media repositories. Templates remain `catalogued`, `not_verified`, and contain no guessed entrypoints or supported operations. Existing owner-edited files are never overwritten.

Validate without writing:

```bash
python tools/generate_specialist_manifests.py --check
```

The generator validates every output against `schemas/specialist-capability-manifest.schema.json` and checks each repository's division owners against the canonical roster. It does not create repositories, push branches, or open pull requests.

## Media Studio dispatch status

The Media Studio manifest is catalogued only. No cross-repository receiver or dispatch secret is active. The receiver is intentionally withheld until the standalone repository exists and concrete, trained render adapters, consent/rights validation, and end-to-end artifact verification are implemented. See `media_studio/docs/CROSS_REPO_DISPATCH_READINESS.md`.
