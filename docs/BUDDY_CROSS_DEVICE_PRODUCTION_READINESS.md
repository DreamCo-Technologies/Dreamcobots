# Buddy Cross-Device Production Readiness

**Status:** Execution contract; not a certification or claim that the listed capabilities are complete.

**Baseline:** `main` at `2e9af65074a015dcd3c126606437e98aff269dd1` when this contract was prepared. States below describe that commit; later evidence replaces them.

**Owner approval:** Required before production deployment, account linking, external writes, spending, device control, or release submission.

## 1. Product outcome

Buddy must be usable from supported phones, tablets, desktop computers, and browser-capable living-room devices through one shared product experience. Users may compare wrapper approaches before selecting one. The PWA remains the universal web baseline; wrapper prototypes must prove a measurable advantage before becoming a release dependency.

Personal Buddy must support local-first use without a required paid AI subscription. Local inference, local storage, and same-network device access are distinct from internet-wide synchronization. Internet sync requires an owner-controlled reachable endpoint or relay; do not describe it as free or available until the deployment, security, and operating costs are measured.

## 2. Existing repository evidence and limits

| Area | Evidence-backed state | Production gate still open |
|---|---|---|
| PWA | `website/manifest.webmanifest`, `website/service-worker.js`, `website/buddy.html`, and install/test pages exist | Validate installability, cache completeness, upgrade recovery, offline behavior, and physical-device behavior |
| Interface studio | 100 manifest presets are present | All presets are `layout_preview` / `previewOnly`; visual layouts do not certify their specialized modules |
| GitHub Pages | Static UI and local planning preview are documented | No model inference, secrets, authenticated private storage, or server-side execution on Pages |
| Local model chat | Backend Ollama adapter is documented as loopback-only and digest-verified | Configure a real model, verify model digest and license, test one-shot and streaming paths, benchmark quality and latency |
| Personal settings | `website/my-buddy.js` stores choices in browser `localStorage` | No evidence of encrypted multi-device sync, device enrollment, revocation, or conflict recovery |
| Voice / media | Consent and media architecture exists in repository docs and code | Full-duplex transport, interruption, wake word, camera/screen streaming, and end-to-end device permissions need runtime evidence |
| Computer actions | A constrained local bridge is documented | Not arbitrary computer control; verify each supported action and approval boundary |
| Distribution | Catalog includes web, mobile, desktop, TV, and other targets | Most targets require packaging, signing, physical testing, store review, or owner setup |

## 3. Wrapper comparison — selection deliberately deferred

Build thin, equivalent prototypes around the same Buddy web client and compare them using the same feature contract.

| Candidate | Intended evaluation | Required proof |
|---|---|---|
| PWA | Universal baseline; install from supported browsers | Offline shell, update lifecycle, push/notification limits, camera/microphone permission behavior |
| Capacitor | Native iOS and Android packaging and plugins | Build reproducibility, permission prompts, camera/audio/background behavior, secure storage, deep links |
| Tauri | Desktop plus mobile packaging where supported | Build support on each target, plugin parity, update/signing model, resource footprint |
| Electron | Desktop alternative | Installer/signing, sandboxing, auto-update, memory footprint, OS integration |

Score each candidate for platform coverage, build reproducibility, accessibility, permission UX, offline behavior, secure storage, update/rollback, startup time, memory, binary size, maintenance burden, and licensing. Record actual measurements and failed cases. Do not select a wrapper from marketing claims or a single successful build. The user makes the final selection after reviewing the comparison.

## 4. Personal Buddy runtime gates

1. Local-first data model: define canonical owner-scoped records, schema versions, export, deletion, backup, and recovery.
2. Local inference: support an explicitly installed and allowlisted local model; verify model identity/digest, license, context size, resource limits, and quality evidence. Clearly show when a device cannot run the selected model locally.
3. Local network inference: allow an owner-controlled LAN runtime without exposing model ports to the public internet.
4. Offline behavior: distinguish cached UI, offline memory, local inference, and unavailable cloud-only actions. No fake responses or silently paid fallbacks.
5. Encrypted synchronization: end-to-end encryption, device enrollment, key rotation, device revocation, replay protection, versioned sync journal, conflict handling, and recovery tests.
6. Internet synchronization: only through a documented owner-controlled endpoint/relay, with authentication, rate limits, backups, monitoring, data export, and measured costs.
7. Privacy: no credentials or private content in URLs, logs, analytics, static Pages assets, or unencrypted browser storage.

## 5. Jarvis capability gates

Each capability must have an adapter, permission model, observable status, denial path, tests, and an explicit statement of what it can and cannot do.

- Speech: push-to-talk baseline, speech recognition, text-to-speech, interruption/cancel, audio-device changes, and optional wake word with visible mute controls.
- Vision: explicit camera/screen capture consent, visible active indicator, pause/stop, purpose limitation, and no background capture without a separate supported permission.
- Conversation: streaming, reconnect, cancellation, conversation persistence, and safe handling of interrupted requests.
- Computer actions: narrowly scoped action registry, preview, exact-action approval for side effects, audit receipt, timeout, and rollback where possible.
- Calendar, reminders, email, browser, and smart home: separate connectors with least privilege; read-only defaults; explicit approval for sends, deletes, purchases, locks, and other consequential actions.
- Proactive behavior: user-configured schedules and triggers, quiet hours, clear notification controls, and no unapproved external action.

A visual HUD, a bot profile, a provider catalog, or a permission prompt alone is not proof of a working capability.

## 6. Required device and platform matrix

Record device model, OS/browser version, viewport, network state, build SHA, test date, tester, result, evidence link, and defect ID for every run.

- iPhone 12: required physical-device baseline; Safari install, standalone launch, offline restart, audio route changes, camera/microphone denial and grant, background/resume, and sync recovery.
- Other supported iPhones and iPads: current and oldest declared supported OS versions.
- Android phone and tablet: Chrome baseline plus at least one alternate supported browser; permission and background behavior.
- Windows, macOS, and Linux: supported browsers plus each wrapper prototype that claims the platform.
- TV / living-room browsers: remote navigation, focus visibility, readable ten-foot layout, and media permissions where available.
- Narrow and wide viewports, touch, keyboard, screen reader, reduced motion, high contrast, and zoom.

Do not claim universal device support until every declared target has a passing, reproducible evidence record. Unsupported targets must be labeled unsupported or unverified.

## 7. Required automated and integration tests

- Static checks: HTML/JS/TS syntax, type checks, dependency and license audit, secret scanning, CSP/security headers, accessibility checks.
- PWA: manifest validation, icon existence and dimensions, service-worker install/activate/update, cache failure recovery, offline navigation, stale asset prevention, and API exclusion from static caches.
- Runtime: authenticated owner isolation, RLS, CSRF/same-origin protections, conversation persistence, SSE streaming, cancellation, reconnect/replay, concurrency, rate limits, and load tests.
- Sync: end-to-end encryption, key rotation, revocation, replay/tamper rejection, concurrent edits, offline queue, conflict resolution, backup/restore, and account deletion.
- Media: explicit permission denial/revocation, visible capture state, audio interruption, device switching, and no capture after stop.
- Actions: least privilege, approval required for side effects, denial, timeout, idempotency, audit receipt, and failure recovery.
- Release: exact commit SHA, reproducible build, signed artifacts, software bill of materials, dependency provenance, rollback test, and post-deployment smoke test.

## 8. Pull-request and merge discipline

1. Inventory open PRs and compare their exact head SHAs with current `main`.
2. Reuse existing PRs when their scope and branch are appropriate; selectively port unique useful commits from stale or conflicting branches.
3. Do not merge a large stale branch solely because some files are useful.
4. Each PR must state scope, files, risks, test commands, exact tested SHA, results, and remaining blockers.
5. Run targeted tests first, then the relevant repository gates; do not weaken tests, security controls, or readiness thresholds to obtain green CI.
6. Re-run checks after any rebase or changed head SHA. A passing run on an older SHA is not evidence for the new head.
7. Keep PRs reviewable and draft while implementation or required evidence is incomplete.
8. Production deployment, release submission, account linking, spending, and consequential external actions require owner approval.

## 9. Release status vocabulary

Use only these states, backed by evidence:

- `NOT_STARTED`
- `SPECIFIED`
- `IMPLEMENTED_UNTESTED`
- `REPOSITORY_TESTED`
- `DEVICE_TESTED`
- `INTEGRATION_TESTED`
- `LIVE_VERIFIED`
- `PRODUCTION_READY`
- `BLOCKED`

A capability reaches `PRODUCTION_READY` only after its required tests pass on the exact release candidate SHA, security/privacy gates pass, required target-device evidence exists, operational monitoring and rollback are verified, and the owner approves release. A documentation entry, UI control, generated catalog, successful build, or planned test cannot advance a capability to that state.

## 10. Initial workstream register

| Workstream | Initial state | Exit evidence |
|---|---|---|
| PR reconciliation and baseline CI repair | `BLOCKED` pending current exact-head triage | PR/commit ledger, green required checks on current SHA |
| PWA cross-device baseline | `IMPLEMENTED_UNTESTED` | Automated PWA suite plus physical-device matrix |
| Wrapper prototypes | `SPECIFIED` | Equivalent builds and measured comparison report |
| Personal local runtime | `IMPLEMENTED_UNTESTED` / partial | Local model inference and persistence verified on named devices |
| Encrypted sync | `NOT_STARTED` for complete end-to-end contract | Security-reviewed sync implementation and adversarial tests |
| Jarvis speech and vision | `BLOCKED` pending complete runtime evidence | Permissioned audio/video integration tests on target devices |
| Computer and home actions | `IMPLEMENTED_UNTESTED` / partial | Per-adapter integration tests and approval/audit receipts |
| Full certification | `NOT_STARTED` | All release gates and exact-SHA evidence |

## 11. Immediate next execution sequence

1. Triage current mainline CI failures and the overlapping open PR backlog.
2. Repair foundational security, build, test, and evidence-gate failures without reducing protections.
3. Add automated PWA/device test coverage and run the iPhone 12 baseline when a physical test device is available.
4. Implement and compare wrapper prototypes; keep the final choice open for owner review.
5. Complete local runtime and encrypted synchronization as separate reviewable changes.
6. Implement Jarvis capabilities as independently permissioned adapters with truthful status.
7. Run integration and release certification on a frozen candidate SHA; present blockers and evidence before any production release.

**Current execution note:** This document records the contract and initial evidence boundaries. It does not assert that these implementation tasks, device tests, or release gates have been completed.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [website/buddy.html](../website/buddy.html); focused test: [tests/buddy-pwa-production-contract.test.mjs](../tests/buddy-pwa-production-contract.test.mjs).
- Component: [website/service-worker.js](../website/service-worker.js); focused test: [tests/buddy-pwa-production-contract.test.mjs](../tests/buddy-pwa-production-contract.test.mjs).
