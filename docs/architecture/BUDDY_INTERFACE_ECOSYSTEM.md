# Buddy 50-Mode Interface Ecosystem

**Status:** Requirements catalogued; implementation and runtime evidence are not implied.  
**Source of truth:** `config/buddy/interface-ecosystem.v1.json`  
**Target:** Existing Dreamcobots Command Center and Buddy application; GitHub Pages is the public preview surface.

## Product commitment

Buddy will expose the 25 Business-First and 25 Revolutionary interface modes as a coherent interface ecosystem, not 50 disconnected applications. All modes share the existing Buddy identity, model routing, memory, capability registry, specialist orchestration, permissions, audit/evidence, and design system. The registry is a requirements catalog, not a claim that these capabilities are already implemented.

## Collections

### Business-first (25)
1. Cashflow Waterfall Wall
2. Boardroom Briefing Table
3. Deal Room Vault
4. Unit-Economics Calculator Grid
5. Audit Trail & Compliance Ledger
6. Scenario War-Game Simulator
7. Cap Table & Equity Modeler
8. Human-AI-Robot Dispatch Board
9. SOP Assembly Line
10. Role-Play Sales & Support Arena
11. Org-Chart Live Pulse
12. Client Dossier Rolodex
13. Shift & Capacity Heatmap
14. Vendor & Bid Comparison Matrix
15. Five-Stage Funnel Pipeline
16. Bootcamp & Skill Mastery Studio
17. Product Launch Countdown Deck
18. Customer Voice Sentiment Radar
19. A/B Copy & Offer Split-Tester
20. Inventory & Supply Chain Map
21. White-Label Client Portal
22. Zero-Inbox Triage Conveyor
23. Meeting Whisperer Overlay
24. Morning Five-Minute Standup
25. Franchise & Multi-Location Grid

### Revolutionary (25)
1. Living Neural Forest
2. Mycelium Network View
3. Symbiotic Companion Aura
4. Memory Palace Architecture
5. Cellular Mitosis Task Splitter
6. Chronobiology Circadian Canvas
7. Time-Scrubber Timeline
8. Parallel Universe Forking
9. Butterfly-Effect Ripple Pond
10. Future-Self / Legacy Dialogue Room
11. Regret-Minimization Horizon
12. Momentum Flywheel
13. Deadline Gravity Well
14. Zero-UI Telepathic Gaze & Whisper
15. Synesthesia Sound-to-Shape Studio
16. Cognitive Load Dimmer
17. Socratic Mirror
18. Dream & Idea Incubator
19. Empathy & Tone Prism
20. AR Desk Surface Projection
21. Council of Mentors
22. Glass-Box Reasoning X-Ray
23. Friction-Zero Gesture Orbit
24. Co-Presence Shared Canvas
25. Silent Guardian Perimeter

The machine-readable registry contains stable IDs, categories, capability IDs, dependencies, lifecycle/evidence states, target surfaces, interaction expectations, and safety contracts for all 50 modes.

## Additional platform capabilities and design refinements

These are cross-cutting requirements that make the 50 modes coherent and trustworthy:

- **Shared Buddy Experience Engine:** one navigation shell, one capability registry, reusable panels, and interchangeable views; do not fork a backend per screen.
- **Capability resolver and honest handoff:** every action resolves to an installed, authorized capability; if absent, show the exact missing connection or guided handoff.
- **Model council and measured routing:** select models by task fit, measured quality, latency, cost, context window, privacy classification, and availability. Catalog metadata alone is not benchmark evidence.
- **Memory and knowledge graph:** separate user memory, tenant data, project records, training corpora, and runtime logs; preserve provenance and access scope.
- **Decision transparency:** show citations, assumptions, tool calls, policy decisions, uncertainty, and concise decision summaries. Never expose or fabricate private hidden chain-of-thought or claim to show literal neural firing.
- **Evidence and audit:** append-only, tamper-evident receipts; signatures and current-revision binding for certification; no green status without verified evidence.
- **Approvals by risk:** sending messages, purchases, financial actions, external writes, publishing, device/robot dispatch, and destructive operations require scoped human approval.
- **Privacy and consent:** explicit opt-in for recording, transcription, voice/likeness use, meeting access, webcam/gaze signals, and family archives; revocation must take effect.
- **Accessible adaptive UI:** user-configurable density, quiet hours, keyboard navigation, reduced motion, screen-reader semantics, and non-gesture alternatives. Do not infer stress, diagnosis, or emotional state from facial expressions.
- **Spatial and hardware fallbacks:** AR, gaze, gesture, and robot interfaces are optional adapters. The ordinary browser experience must remain usable without special hardware.
- **Forecasting and experiments:** visually distinguish measured results, estimates, model predictions, and hypothetical scenarios; display assumptions and uncertainty.
- **Tenant isolation and white-label controls:** strict per-tenant data isolation, roles, entitlements, branding, audit, export, and deletion workflows.
- **Resilience:** loading, empty, offline, permission-denied, provider-unavailable, rate-limited, partial, and error states on every mode.
- **GitHub Pages boundary:** static Pages may host previews, public catalogs, and client-only tools. It must never contain API keys or claim to execute private backend work, persistent background agents, or authenticated provider actions.

## Required interface contract

Every mode must implement or explicitly declare:

1. Stable `interface_id` and `capability_id`.
2. Typed input/output schema and validation.
3. Required scopes, data classification, consent, and approval policy.
4. Loading, empty, success, partial, blocked, unavailable, and error states.
5. Accessible keyboard and screen-reader interactions; mobile responsive behavior.
6. Source/provenance display for retrieved or generated business facts.
7. Cost/usage display when a metered provider is involved.
8. Audit receipt for every consequential operation.
9. Cancellation, timeout, retry/idempotency, and recovery behavior where relevant.
10. Unit, integration, accessibility, security, and regression tests.

## Delivery sequence

1. **Registry and navigation:** canonical catalog, shared interface shell, search/filter, detail panels, and truthful evidence badges.
2. **Core trust and platform:** capability resolver, typed adapter contracts, identity/tenant scopes, approvals, event stream, audit receipts, and error handling.
3. **High-value operational modes:** audit ledger, dispatch board, Bootcamp, inbox triage, cashflow, scenario simulator, CRM, and launch/funnel tools.
4. **Knowledge and decision modes:** mycelium graph, memory palace, timeline, council, forest, ripple/impact analysis, and Socratic Mirror.
5. **Spatial and adaptive modes:** optional AR, gaze, gesture, voice, co-presence, and ambient interfaces with accessible fallbacks.
6. **Remaining modes and certification:** implement each mode against its capability contract; run integration, security, accessibility, benchmark, and regression suites.

## Acceptance gate

A mode is **implemented** only when its primary user journey works against its typed contract and tests. It is **sandbox_verified** only with a recorded isolated execution. It is **benchmark_verified** only against a named, reproducible benchmark. It is **regression_verified** only after relevant prior behavior is retested. It is **production_verified** only with fresh evidence from the intended production environment and exact revision.

A decorative card, static mock, plan, catalog record, disconnected button, synthetic sample, or green CI badge does not satisfy these gates.

## Non-negotiable safety details

- Email sending, contract acceptance, purchasing, payments, external outreach, publishing, account changes, production deploys, and physical robot dispatch are never silently triggered by a gesture or model suggestion.
- Voice cloning and likeness use require verifiable subject-specific consent, purpose, scope, expiry, and revocation.
- Meeting and audio capture require explicit user/platform/participant permissions where applicable.
- No webcam micro-expression analysis or inferred health/emotional state is required for adaptive layouts.
- Model council outputs are attributable specialist opinions, not independent truth; disagreements and sources remain visible.
- Scenario futures are hypothetical; never rewrite historical facts with simulated outcomes.
- Public Pages previews use synthetic/demo data clearly labeled as such and contain no secrets.


## Public interface explorer

The Pages catalog is published at `website/data/buddy-interface-ecosystem.json` and rendered by `website/buddy-interface-studio.html` with `website/buddy-interface-studio.js`. The shared site navigation and Buddy Explore menu link to the studio. The browser can filter the 50 catalog entries, inspect dependencies and safety contracts, and prepare a typed local-only task brief. It does not execute provider actions or assert backend readiness. The canonical source remains `config/buddy/interface-ecosystem.v1.json`; `tests/buddy-interface-studio.test.mjs` requires the public mirror to match it exactly.
