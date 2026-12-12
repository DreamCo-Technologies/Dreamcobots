# Batch 01 — top 20 issue root causes

Date: 2026-12-12
Repository: `DreamCo-Technologies/Dreamcobots`
Base: `main`
Branch: `fix/batch-01-top-20-root-causes`

## Scope

This batch ranks 20 distinct root-cause families from the latest open issue sample and inspected Actions/source evidence. Multiple issue records can represent one root cause. This is not a claim that every issue in the repository has been scanned or closed.

Priority order is based on security/privacy risk, core product blockers, repeated CI impact, and cross-repository dependencies.

## Root-cause register

| # | Priority | Root cause | Evidence / linked issues | Status in this batch |
|---:|---|---|---|---|
| 1 | P0 | Historical secret-scan findings are not yet fingerprint-triaged or confirmed rotated | #19035; Gitleaks report: 283 findings across 96 commits, 45 unique file/rule pairs | Owner/security action required: inspect redacted artifact, rotate confirmed live credentials, narrowly allowlist only verified fixtures |
| 2 | P0 | Biomedical reference baseline requires independent provenance and rights checks | #19286; current main already independently validates reference origin, item manifest, rights and privacy; focused regression tests exist | Code appears implemented on current main; rerun focused suite and obtain independent privacy/rights review before closure |
| 3 | P1 | 14 specialist assistant repositories are missing or not independently adopted | #19279 | Organization/repository access and owner action required; do not substitute language/platform repos |
| 4 | P1 | Specialist PRs are stale/diverged from current main and exact-head evidence is missing | #19351 | Refresh after baseline PR #19345 is merged by owner; rerun CI at exact heads |
| 5 | P1 | O*NET task inventory is documented but no verified generated source snapshot or lane mappings exist | #19042 | Requires official source download, release/hash/license provenance, deterministic snapshot, reviewed mappings |
| 6 | P1 | Core Model Foundry trainer still has a Transformers/Hub-dependent legacy entrypoint rather than a fully native offline training lifecycle | #18991 | Architecture workstream; preserve legacy path until native parity and offline evidence pass |
| 7 | P1 | 500-model benchmark matrix is catalog/prospectus-only; execution runner is unimplemented and verified rows remain zero | #18627, #19333 | Implement real allowlisted adapters and signed receipts; no synthetic benchmark passes |
| 8 | P1 | Buddy local runtime/model registry lacks complete lifecycle, verified adapters, hardware-aware placement and operations evidence | #19289 | Broad product workstream; integrate existing runtimes and verify per capability rather than claim parity |
| 9 | P1 | Opportunity/civic engine has lanes and architecture but lacks provider adapters, authenticated orchestration, scheduled execution and tenant-safe document workflows | #19288 | Implement provider-specific adapters after terms, authorization and source-freshness gates |
| 10 | P1 | Trading platform scope exceeds existing paper-broker/backtest implementation; live execution and prop rewards are not authorized/verified | #19287 | Build in stages; paper/replay first, risk controls and compliance before any live execution or rewards |
| 11 | P1 | CAP-001–CAP-300 canonical source is absent and GCAP ownership keys do not resolve to canonical division IDs | #19037 | Owner must supply authoritative source; keep unknown mappings unresolved; do not fabricate taxonomy |
| 12 | P1 | Production readiness gate lacks required operational, security, deployment, rollback, cost and runtime evidence/configuration | #19330, #5124 | Correct fail-closed behavior; gather real attestations and live-environment configuration |
| 13 | P1 | Four-folder acceptance failure has not been reduced to named failing tests/files in the inspected incident | #19328; run 48701367694 | Retrieve targeted-folder diagnostic artifact and fix individual causes; do not lower zero-failure threshold |
| 14 | P1 | macOS native Arena job was cancelled, leaving platform validation incomplete | #19331; run 48608030456 | Cancellation reason unknown from available job summary; inspect event/cancel actor and rerun macOS profile |
| 15 | P2 | Government navigator regression test used a hyphen where canonical enum uses underscores | #19333; run 48597208140 | Corrected in separate draft PR #19376; awaiting exact-head CI |
| 16 | P2 | AI College approval counter recognized boolean approval only, not structured approval records | #19332; run 48598639676 | Corrected in separate draft PR #19376; awaiting exact-head CI |
| 17 | P2 | Division-model test asserted obsolete policy wording despite canonical full-weight training policy | #19327/#19329; run 48702239997 | Corrected in separate draft PR #19376; awaiting exact-head CI |
| 18 | P2 | Native trainer test passed a removed/unsupported test-only keyword to the internal training implementation | #19267; run 48021269813 | Fixed in this batch by removing the unsupported keyword from the test fixture; production validation gate remains unchanged |
| 19 | P2 | Course-track aggregate count assertion drifted from source inventory (observed 4,755 lessons vs 4,751 expected) | #19293/#19290/#19284; runs 48426152571, 48419119900, 48286715995 | Historical repeat; inspect exact failing commit/source deltas before editing the count contract; do not hardcode a compensating +4 |
| 20 | P2 | Five-minute repository health audit failed while parsing tracked file/PR inventory | #19269; run 48020352798 | Historical run reported a Python syntax error in `tests/test_generate_65_division_recipes.py`; current main file is syntactically structured, so rerun current workflow before declaring it active |

## Implemented change in this PR

### Native trainer test/API mismatch (#19267)

The failing test called `_train_local_stage_impl(..., test_only_allow_noncanonical=True)`, but the current internal function signature does not accept that keyword and no implementation branch consumes it. The test already calls the internal implementation directly with a canonical 45M fixture. The unsupported argument was removed rather than adding an unused bypass parameter to production training code.

This preserves the production entrypoint's strict exact-45M recipe gate and does not weaken signed manifest, rights, division isolation, holdout or network controls.

## Related work not duplicated here

PR #19376 already contains three regression fixes for root causes #15–#17 and a broader audit note. It remains a separate draft and must pass its own exact-head checks. This batch does not copy those edits or depend on that branch.

## Verification and exit criteria

- [x] New batch branch created from current `main`.
- [x] Native trainer test fixture updated to match the current internal API.
- [x] This ranked root-cause register added.
- [ ] Focused native trainer suite passes on this PR head.
- [ ] Required repository CI passes on this PR head.
- [ ] Security finding fingerprints inspected and confirmed live credentials rotated or narrowly allowlisted with evidence.
- [ ] Blocked product workstreams have source/owner inputs and implementation PRs.
- [ ] Historical incidents are rerun against current main before being treated as active.

No production readiness, training completion, benchmark verification, specialist runtime verification, or credential remediation is claimed by this PR.
