# DreamCo Project Conversation and Source-Corpus Reconciliation

**Primary repository:** `DreamCo-Technologies/Dreamcobots`  
**Tracking PR:** [#17412 — Historical PR reconciliation ledger](https://github.com/DreamCo-Technologies/Dreamcobots/pull/17412)  
**Companion registry PR:** [#17173 — Conversation requirements registry](https://github.com/DreamCo-Technologies/Dreamcobots/pull/17173)  
**Initial Library inventory:** 2026-11-18  
**Status:** Initial corpus discovery and partial content review. This is NOT a claim that every DreamCo chat, file, or requirement has been fully read or reconciled.

## Scope expansion

The existing `CHAT-01` through `CHAT-15` / 210 D01-D14 matrix is a useful initial index, but it must not be treated as the complete DreamCo project conversation history. This ledger expands scope to every accessible DreamCo project conversation, Project Library artifact, historical chat draft, approved user requirement, implementation handoff, patch, archive, PR, issue, and relevant source reference.

Preserve provenance. Distinguish user-authored requests/approvals from assistant proposals. A draft, assistant suggestion, generated patch, or uploaded artifact is not itself proof of approval, implementation, or successful execution.

## Initial Project Library inventory

A recursive Library listing returned **30 files**. Five Markdown files, two patch files, and ten ZIP archives are especially relevant to engineering and conversation reconciliation. The remaining 13 files are media assets; include them in the inventory and inspect only where they are linked to a product requirement, UI, or design reference.

### Markdown source files

| Source ID | File | File ID | Initial review |
|---|---|---|---|
| LIB-MD-001 | `Pasted markdown.md` | `file_00000000ec84822fa5494193f142c5c9` | Read; 644 lines. Historical conversation transcript covering learning techniques, thinking strategies, repository organization, ChatGPT/GitHub integrations, GitLab/AWS/Ansible/Terraform/Kubernetes/Grafana/Prometheus/SonarQube/ELK/HashiCorp/CircleCI, task-focused benchmarks, memory/performance, price comparison, free data, camera/vision and hand gestures, 100 thinking techniques, 100 resources/APIs, Stripe and autonomous business/revenue concepts. |
| LIB-MD-002 | `Pasted markdown(1).md` | `file_000000003b00820c8cc8186bfcaac056` | Partial read; 7,374 reported lines; large Master Codex Implementation Directive. Must process in deterministic line batches. |
| LIB-MD-003 | `Pasted markdown(2).md` | `file_000000000c6881f5bcaee6cee9b58e2b` | Partial read; same reported byte size as LIB-MD-002. Possible duplicate, NOT hash-verified. Retain both source references until exact content comparison. |
| LIB-MD-004 | `BUDDY_BOOTCAMP_PR_DRAFT.md` | `file_0000000026fc81f588efad33b9d4678d` | Read; 37 lines. Draft only; explicitly not opened/pushed. Proposes learning scheduler, dataset admission gates, model-agnostic Bootcamp paths, evidence/checkpoint promotion, existing-system reuse, and production isolation validation. |
| LIB-MD-005 | `PULL_REQUEST.md` | `file_000000004b3881f5bb430b500424e7e8` | Read; 31 lines. Draft only; explicitly not opened/pushed. Buddy Bootcamp v5 prototype; claims 43 local fixture tests in supplied package, not live provider/device/training/deployment verification. |

### Patch artifacts

| Source ID | File | File ID | Initial review |
|---|---|---|---|
| LIB-PATCH-001 | `dreamco-unified.patch` | `file_00000000e95481f58e3ed692809b2287` | 935,399 bytes; not yet fully reviewed/applied. |
| LIB-PATCH-002 | `dreamco-unified(1).patch` | `file_00000000e064820d805055c4a0082bea` | 935,399 bytes; partial content read; likely duplicate candidate, not byte/hash verified. Visible patch sections include an overnight offline certification workflow, Codex handoff, division catalog, practice-only Bootcamp candidates, and source requirements. Never apply wholesale. |

### ZIP/archive artifacts

| Source ID | File | File ID | Initial review |
|---|---|---|---|
| LIB-ZIP-001 | `buddy_bootcamp_integration_v2.zip` | `file_00000000430881f5a2bcd32a9767e60c` | Archive inventory/content not yet inspected. |
| LIB-ZIP-002 | `buddy_bootcamp_integration_v3.zip` | `file_00000000620881f5ba8ad1143649c456` | Archive inventory/content not yet inspected. |
| LIB-ZIP-003 | `buddy_bootcamp_integration_v4.zip` | `file_000000009f1481f59e7ae3191e500312` | Archive inventory/content not yet inspected. |
| LIB-ZIP-004 | `buddy_bootcamp_integration_v5.zip` | `file_00000000cd4081f59922870e625c217e` | Archive inventory/content not yet inspected. |
| LIB-ZIP-005 | `buddy_bootcamp_model_paths.zip` | `file_00000000c35081f587d46d5c31eb7aa0` | Archive inventory/content not yet inspected. |
| LIB-ZIP-006 | `buddy_bootcamp_scheduler.zip` | `file_0000000049a481f583a300d31f58ec71` | Archive inventory/content not yet inspected. |
| LIB-ZIP-007 | `buddy_bootcamp_v5_pr_candidate.zip` | `file_00000000c35481f58bacdb90fe96fd07` | Archive inventory/content not yet inspected. |
| LIB-ZIP-008 | `dreamco-codex-implementation.zip` | `file_00000000d16c820eba41b9d2117018a9` | Archive inventory/content not yet inspected. |
| LIB-ZIP-009 | `dreamco_codex_handoff.zip` | `file_00000000ba5881f69737cf955829f36b` | Archive inventory/content not yet inspected. |
| LIB-ZIP-010 | `dreamco_completion_system.zip` | `file_000000008cb881f59a97212f473d61e5` | Archive inventory/content not yet inspected. |

### Media assets

The initial listing also found 13 image/video assets. They remain in the corpus inventory; inspect and map them when they represent DreamCo UI concepts, logos, workflows, or other source-backed design requirements. Do not assume they are irrelevant or treat them as engineering source code.

## Requirement domains already surfaced

The initial transcript and visible sections of the master directive/patch surface these domains. This is a discovery index, not a completed requirement extraction:

1. Learning techniques as distinct modules with their own reasoning/logic; spaced repetition, interleaving, Feynman technique, brainstorming, creative problem solving, working backwards, lateral/linear/breakthrough thinking, heuristics, visualization, bot competition, and a proposed complete set of 100 distinct strategies.
2. A separate catalog of 100 free resources/APIs; provenance, rights, availability, integration, and cost verification.
3. Buddy's teacher/student learning system, research, practice, benchmark loops, memory efficiency, task focus, resumable task queues, council review, and measurable improvement.
4. Model/provider integrations and routing across approved APIs/tools; GitHub, ChatGPT integrations, GitLab, AWS, Ansible, Terraform, Kubernetes, Hermes Agent, Grafana, SonarQube, Prometheus, ELK, HashiCorp, CircleCI orbs, and other requested services. Each is a request to assess/implement, not proof of connection.
5. Model architecture, model training, fine-tuning, distillation, open-weight model choices, tokenization, datasets, training jobs, and honest separation between inference, retrieval, prompt changes, adapters, and weight updates.
6. Task-specific benchmarks that measure quality, speed, reliability, memory, efficiency, and cost; decomposed tasks, retries, learning paths, and no fabricated mastery.
7. Repository organization, clean architecture, docs, code quality, reusable wrappers/adapters, integrations, source registries, and developer workflows.
8. Autonomous research and business/revenue opportunities involving websites and platforms such as Fiverr, Amazon, Shopify, YouTube, Facebook, Stripe, and creator workflows. Preserve user intent while requiring platform authorization, user consent, fraud prevention, legal compliance, spending controls, and human review for sensitive actions.
9. Cost and product comparison, grocery/list optimization, insurance rate comparison, free/open datasets and data sources.
10. Camera/vision product identification and valuation (laptops, coins, collectibles), web research, and possible gesture interaction; requires explicit device permissions, privacy, accuracy disclosures, and safe handling of biometric/sensitive signals.
11. Buddy Bootcamp prototypes: scheduler, learning paths, model routing, source permissions, dataset licensing/provenance/privacy, device/connectivity capability, evidence records, checkpoint promotion, held-out benchmarks, and rollback.
12. Full platform/OS architecture from the master directive: Buddy orchestration, bots/divisions, registries, task queues, control plane, command centers, GitHub Pages, model lab, capability graph, integrations, offline/local/cloud execution, security, tenancy, auditability, resilience, and release gates.

## Master directive and patch review notes

The large Master Codex Implementation Directive includes non-negotiable preservation rules: do not rebuild from scratch, delete historical Markdown/bots/branches, weaken tests, fabricate benchmarks, claim integrations, or claim production readiness without evidence. It requires capability lifecycle evidence (catalogued, implemented, sandbox verified, benchmark verified, regression verified, production verified) and explicitly states green CI is not proof of production readiness.

Visible patch sections propose offline certification, generated Pages, practice-only Bootcamp data, division metadata, and a Codex application handoff. The patch itself warns that generated catalogs and unnamed slots are not evidence of real unique bots/capabilities, and that production readiness must remain false until proven. These patch details must be compared to live main and PRs before any port.

## Cross-reference to current conversation registry and PR work

- Existing conversation registry: `docs/DREAMCO_MASTER_REQUIREMENTS_REGISTRY.md`, currently CHAT-01…CHAT-15 and 210 D01-D14 pairs (all explicitly unverified).
- Registry correction is on the branch for PR #17173, commit `ceeb0317bfe141edb07b91988e93fcc8499528d4`; PR remains open/unmerged unless freshly verified otherwise.
- PR reconciliation ledger: this PR's companion `docs/engineering/PR_RECONCILIATION_LEDGER.md`; initial inventory reports 699 PRs, with 0 fully forensic-reviewed at the time of that snapshot.
- Related historical engineering candidates discovered in prior work include #15255, #15256, #15257, #15258, #16911, #17121, #17122, #17123, #17169, #17170, #17173, #16600, #13176, #16757, #14849, #14014, and #13195. These are candidates and must be freshly reviewed; do not assume merged, safe, or complete.
- Prior failure/blocker notes include deployment-trigger isolation not yet verified; invalid JSON/manifests and generated evidence gaps; PR conflicts; and missing governed authentication/OAuth tests. Refresh all current states before action.

## Stable source and requirement identifiers

Use stable IDs in future additions:

- Conversation: `CHAT-###` for existing registry IDs; use a new sequential ID only after checking no collision.
- Library source: `LIB-MD-###`, `LIB-PATCH-###`, `LIB-ZIP-###`, `LIB-MEDIA-###`.
- Requirement: `DCR-####` (DreamCo Canonical Requirement), with a short immutable title.
- Source locator: file ID + version + line/section, or conversation ID + message reference/date/title.
- Implementation evidence: repository/path + commit SHA; PR/issue number; workflow run/job ID; test command/result; benchmark suite/run ID.

For each requirement preserve: exact user wording or faithful minimal excerpt; user approval/constraint; priority; NOW/NEXT/LATER/BLOCKED; canonical duplicate group; source locator(s); implementation paths; PRs/issues; tests/evidence; lifecycle state; owner decision; blockers.

## Safety and integration rules

- Do not apply either patch or any ZIP wholesale. Inspect archive entries first; reject path traversal, symlinks, unexpected binaries, secrets, unlicensed dependencies, and collisions.
- Compare every candidate file against current main and open PR diffs. Reuse existing systems and preserve unique capabilities.
- No direct writes to main, mass merge, force push, branch deletion, deployment, paid compute/API usage, production migration, or production data modification as part of corpus reconciliation.
- Create focused feature branches/PRs with source references and tests. Keep incomplete proposals documented as drafts/blocked rather than silently presenting them as implemented.
- For learning/training datasets, unknown rights = blocked from training; discovery and metadata review are not ingestion.
- For financial, commerce, creator voice/image, camera/vision, biometric/gesture, healthcare/legal/employment/housing, or personal-data workflows, include authorization, consent, security, privacy, fraud prevention, and human-control requirements.

## Initial coverage counters (2026-11-18)

| Measure | Current evidence |
|---|---:|
| Library files discovered | 30 |
| Markdown files discovered | 5 |
| Markdown files fully read | 3 (Pasted markdown.md, BUDDY_BOOTCAMP_PR_DRAFT.md, PULL_REQUEST.md) |
| Large Master Directive copies | 2 discovered; partially reviewed; exact duplicate comparison pending |
| Patch files | 2 discovered; one partial content inspection; exact comparison pending |
| ZIP archives | 10 discovered; archive inventories not yet inspected |
| Media files | 13 discovered; relevance review pending |
| DreamCo project conversations in existing registry | 15 |
| Existing canonical D01-D14 pairs | 210, unverified |
| Total DreamCo project conversations | UNKNOWN — do not infer from the 15-entry registry |
| Requirements extracted from entire corpus | IN PROGRESS — no complete total yet |
| Requirements mapped to code/tests/PR evidence | IN PROGRESS |
| Fully reconciled source artifacts | 0 (initial corpus discovery only) |

## Next deterministic work batches

1. Read the complete Master Directive copies in bounded line ranges; compare exact content/hash and retain both provenance IDs.
2. Read and compare the two patch files; produce changed-path inventory and extract each candidate hunk/requirement.
3. Inspect every ZIP central directory and file manifest safely before extracting selected text/code; compare versions v2-v5 and identify actual deltas.
4. Map Bootcamp drafts, ZIPs, patch candidates, and historical PRs to the same canonical requirement IDs; avoid duplicate implementation.
5. Retrieve all accessible DreamCo project conversation records and compare with CHAT-01…CHAT-15; add missing chats and requirements without inflating counts.
6. Cross-reference all extracted requirements against live main, relevant branches, PRs, issues, tests, workflows, and Pages.
7. Create focused implementation PRs only for safe, sufficiently specified work; report exact commits and checks.
8. Continue until all accessible source files and conversations have complete review status or an explicit inaccessible/blocked reason.

**Completion rule:** This corpus is not complete until every accessible DreamCo conversation and source artifact has a recorded inventory entry, content-review status, extracted requirements, duplicate/overlap mapping, and traceability to implementation or an explicit blocker.


## Follow-up forensic batch — 2026-11-18

### Exact duplicate verification

The two Master Directive files were materialized and SHA-256 compared. Pasted markdown(1).md and Pasted markdown(2).md are byte-for-byte identical: SHA-256 6544cdfbbb11db0a0389b63a0f0c5ae0c5f903e95fc8470209f3dd294b3ab89e; 108,560 bytes; 7,374 lines. Retain both Library IDs as separate provenance records, but process the shared content once. The unique directive has 311 numbered sections. Its scope includes the primary repo and six additional DreamCo repositories named for comparison; none should be blindly merged.

The two unified patch files are also byte-for-byte identical: SHA-256 817c07ff73535569e95cc9aa58885ae3619404032f46a2514c63e89fee53ec19; 935,399 bytes. Retain both source IDs, but review the 1,566-line unique patch once. No patch has been applied.

### Archive integrity and source review

All ten ZIPs were inventoried. CRC checks passed; safe source files were extracted into an isolated inspection directory. Absolute-path and parent-traversal entries were excluded from extraction. Python bytecode/cache files were excluded from source review. A simple high-confidence credential-pattern scan did not flag likely API/private-key strings; this is not a substitute for a full secret scanner.

Manifest highlights: Bootcamp v2 has 11 entries; v4 has 18 entries and adds routing policy, model router, capability manager, source policy and tests; v5 has 20 entries and adds routing evidence and tests; model-path and scheduler bundles contain Python bytecode caches; the v5 PR candidate has 22 entries; the Codex implementation has 144 entries including DreamCo modules, generated division/operations data, source requirements, tests, workflow and website pages; the handoff has four entries; the completion system has nine entries. The v3 archive is included in the ten-file inventory and requires the final delta review alongside the other versions.

### Local fixture test results (not repository CI or production evidence)

Tests were run from extracted source trees in the local isolated environment:

| Artifact | Result | Interpretation |
|---|---:|---|
| Bootcamp v2 | 15 passed | Local fixture tests only |
| Bootcamp v4 | 35 passed | Local fixture tests only |
| Bootcamp v5 | 43 passed | Local fixture tests only |
| v5 PR candidate | 43 passed with corrected package path | Initial root invocation failed import collection; package-root PYTHONPATH resolved collection |
| Completion system | 3 passed with package root on PYTHONPATH | Read-only starter; receipt links are not independently validated |
| Codex implementation | 15 passed | Local fixture tests only |

These results do not prove integration with the live repository, real model providers, devices, training jobs, deployment, or production data. Do not promote any capability above sandbox_verified based solely on these tests. The v5 PR candidate README and PULL_REQUEST draft remain proposals, not an opened/merged PR.

### Master directive content review

The unique 7,374-line directive's 311 numbered sections were inventoried by heading. Topics include repository preservation, evidence taxonomy, Pages command center, Actions/control plane, repair and benchmark systems, Buddy Bootcamp, 100 learning strategies, model/provider integrations, 500-model benchmarking, ontology, bot/division systems, global learning, local Mac/desktop/device control, memory, autonomy/task execution, revenue/payments, connectors, website/app builders, research, simulations, real estate, vision, privacy, tenancy, security, production readiness, CI, model weights/distillation, marketplace, CRM/sales, cost controls, RAG, auditability, API/database design, customer provisioning, and implementation order. Heading inventory is complete; requirement-by-requirement extraction and live-code mapping remain in progress.

### PR #17412 check snapshot

For PR #17412 head SHA ca452a552ef2abaf9994f109cb50b87175709dd8, ten PR-triggered workflows completed successfully: CodeQL Security Scan, Superbot Repository Inventory, Dependency Review, Keep Green, Code Trust Gate, DreamCo PR Review Guardian, Benchmark Tracker, DreamCo PR Review Manifest, Buddy Preventive Engineering, and Repository Test Matrix. Dependabot auto-merge was skipped. This is a successful documentation-PR check snapshot only; it does not certify DreamCo production readiness or authorize merging.

### Updated coverage counters

| Measure | Current evidence |
|---|---:|
| Library files discovered | 30 |
| Master Directive copies | 2; exact duplicate verified; heading inventory complete, detailed extraction in progress |
| Patch files | 2; exact duplicate verified; patch application prohibited pending hunk-level comparison with live code |
| ZIP archives | 10; manifests inspected; cross-version delta review remains |
| Local fixture tests | v2 15, v4 35, v5 43, v5 candidate 43, completion system 3, Codex bundle 15 passed |
| Media files | 13; visual/product relevance review pending |
| DreamCo project conversations in existing registry | 15 |
| Total DreamCo project conversations | UNKNOWN |
| Requirements extracted from entire corpus | IN PROGRESS |
| Requirements mapped to live code/tests/PRs | IN PROGRESS |
| Fully reconciled source artifacts | IN PROGRESS; not certified complete |

### Next deterministic work

1. Compare Bootcamp v2-v5 and PR-candidate source files by path/hash; document actual deltas and select no implementation until live-main comparison is complete.
2. Review the 144-file Codex bundle's source requirements, code, generated artifacts, certification output and website against live repository architecture.
3. Review all 1,566 patch lines by hunk and changed path; compare with main and open PRs before proposing any selective port.
4. Continue line-by-line requirement extraction from the 311-section directive and transcript, with stable DCR IDs and exact locators.
5. Enumerate accessible Project conversations beyond the existing 15-item registry; unknown totals remain explicitly unknown.


### Bootcamp version delta and v3 test follow-up

Bootcamp v3 was separately materialized and inspected: 25 archive entries, CRC passed, 51,714 uncompressed bytes. It adds source_policy.py and model_router.py plus corresponding model-router tests compared with v2. Local isolated fixture tests: v3 23 passed. Cross-version shared files are identical by SHA-256 where checked: learning_pipeline.py, scheduler.py, the learning/scheduler tests, and the path bootcamp remain unchanged across v2-v5; model_router.py and source_policy.py appear in v3 and remain unchanged in v4-v5; v4 adds capability_manager.py and routing_policy.py with tests; v5 adds routing_evidence.py and tests. Test totals rise v2 15, v3 23, v4 35, v5 43. This is a staged prototype progression, not evidence that the code is integrated into Dreamcobots or production.


## Daily corpus update — 2026-11-24

**Current repository snapshot:** `adc02c1ed95e225d33870ff696808bf95de67234`

### Source inventory refresh

- The recursive Project Library listing still returns **30 files**: 5 Markdown, 2 patch files, 10 ZIP archives, and 13 media assets. No new Library artifact was discovered in this refresh.
- The initial review states above remain unchanged: `Pasted markdown.md` was previously read; the two large Master Codex directive copies remain partial and not hash-verified; the two unified patch files remain partial and not hash-verified; all 10 ZIP archives remain uninspected; the 13 media assets remain uninspected.
- The current Files conversation surface returned **0 current-conversation file attachments**. This does not mean there are no historical conversations; it means no full additional transcript was available from that file surface during this run.
- The existing `CHAT-01`…`CHAT-15` / 210 D01-D14 registry remains an initial index, not proof of complete chat-history coverage. No new CHAT number is assigned without a full source transcript and stable message locator.

### Current-turn source record

Add the current user message as a source record without inventing a conversation ID:

- **Source ID:** `SRC-CURRENT-2026-11-24-DAILY-ENGINEERING`
- **Locator:** current user message, sections “DAILY TEACHING CURRICULUM”, “DAILY TRAINING AND DISTILLATION WORKFLOW”, “DATABASE ARCHITECTURE, ROUTING, AND DATASET INTELLIGENCE”, “ADDITIONAL REQUIRED DAILY MARKDOWN / BUILD-PLAN RECONCILIATION”, “PULL REQUEST FORENSIC RECONCILIATION”, and “DREAMCO PROJECT-WIDE CHAT AND LIBRARY SOURCE RECONCILIATION”.
- **Canonical requirement mappings introduced/confirmed:** `REQ-DAILY-5-LESSONS-PER-DIVISION`; `REQ-WEEKLY-REAL-BUDDY-TRANSCRIPT-EVALUATION`; `REQ-DATABASE-ROUTING-AND-SOURCE-REGISTRY`; `REQ-DATASET-RIGHTS-QUALITY-LINEAGE`; `REQ-ALL-MARKDOWN-MD-MDX-COVERAGE`; `REQ-ALL-STATE-PR-FORENSICS`; `REQ-PROJECT-WIDE-CHAT-LIBRARY-CORPUS`. These IDs map to this current-turn source; they do not imply implementation or verification.

### Repository evidence mapped to current requirements

- **Daily lessons:** PR #18207's planner defines five daily slots per each of 65 canonical divisions (325 slots). Its current curriculum-generation check passed, but the slots still require authored/admitted lesson content; no 325 completed lessons or student mastery is claimed.
- **Weekly transcript evaluation:** PR #18207's weekly audit tests pass, but the run reports `BLOCKED` because `approved_transcript_manifest_missing`; transcript count is 0. No transcript was evaluated by a real Buddy model this week, and no transcript data was used for training.
- **FreeCodeCamp discovery:** the workflow produced metadata-only video/catalog and routing counts. It did not download videos, audio, or transcripts, and did not train model weights.
- **Database routing:** main contains `buddy/datasets/database_router.py`, `config/buddy-database-source-registry.json`, `buddy/datasets/hub.py`, and `buddy/datasets/postgres_catalog.py`. The router is policy-only and never connects or executes SQL. The registry contains four source records and is `DOCUMENTED_NOT_CONNECTED`; none is eligible for routing. Supabase and Firebase/Firestore are listed as unverified candidates, not connected services.
- **Dataset inventory:** two logical repository dataset records are present: the O*NET Occupation Synthesis Pack (versions 0.0.1 skeleton and 0.0.2 44-row sample) and the Computer Science 11.0701 career-pathway candidate. The O*NET 0.0.2 asset gate is `approved_for_private_use`, but its overall quality report is partial, the dataset evaluation scorecard and benchmark are not run, and there are no train/validation/holdout splits. The CS candidate also has a private-use gate outcome but its source asset is not present under the candidate package path and its file integrity is not verified. Counts: **2 discovered/cataloged logical records; 2 private-use gate outcomes (one with an asset-integrity warning); 0 fully quality-approved; 0 training-ready; 0 used in an actual training run.** Do not interpret private-use approval as training approval.
- **Markdown coverage:** the main Git tree contains **1,676 `.md` files and 0 `.mdx` files**. The automated audit generated on the PR #18210 branch at `2026-11-24T14:49:35Z` scanned **1,675 documents**; the only excluded file is the generated report itself (`reports/MARKDOWN_IMPLEMENTATION_GAP_AUDIT.md`, self-exclusion). It detected 11,924 actionable claim lines, 112 documents with missing path references, 1,590 without implementation references, 68 with implementation references but no test references, and 389 inventory-count claims requiring review. Nine repository Markdown documents were also read directly in this pass. This automated path/claim scan does not prove runtime behavior; requirement-to-code/test verification remains outstanding. Main's collector still uses `*.md`; PR #18210 adds `*.mdx` support, and its safe-repair suite passed 75 scoped tests.
- **PR traceability:** current all-state GitHub listing has 800 PR records across eight non-empty pages; full forensic review remains 0. See the companion PR ledger's 2026-11-24 update.

### Gmail project signals

The DreamCo/GitHub/Buddy search returned 50 relevant thread results; four relevant threads were expanded for PR/workflow context. Only project subjects, technical decisions, and run/PR evidence were used. No unrelated personal email, credentials, raw personal correspondence, or third-party personal data was used as training material.

### Remaining corpus work

Continue deterministic line-range processing for the two large Master Codex directive files; compare patch hashes and inspect both patches; inventory each ZIP safely before reading contents; inspect the 13 media assets where they correspond to source-backed requirements; retrieve full historical conversation sources and stable message locators beyond CHAT-01…CHAT-15; map every extracted requirement to current code, tests, PRs, commits, and runtime evidence. Corpus coverage remains partial and must not be marked complete.


### Follow-up approvals and study-scope additions — 2026-11-24

The user subsequently approved the daily engineering plan and explicitly added Tolkien study, freeCodeCamp metadata/transcript study, and expansion of the study-resource catalog. Preserve these as distinct user-originated requirements rather than treating them as assistant suggestions:

| Source ID | User-originated requirement | Canonical requirement ID | Repository mapping | Status |
|---|---|---|---|---|
| `SRC-CURRENT-2026-11-24-TOLKIEN-01` | Add Tolkien training/study to Buddy's curriculum | `REQ-TOLKIEN-STUDY-CURRICULUM` | PR #18214: `config/buddy-study-resources-1101-1200-expansion.json`, `docs/BUDDY_TOLKIEN_STUDY_TRACK.md`, `docs/UNIVERSAL_STUDY_RESOURCE_EXPANSION.md` | Curriculum defined; rights-gated; not completed by Buddy |
| `SRC-CURRENT-2026-11-24-FCC-01` | Study freeCodeCamp datasets/resource metadata and transcripts | `REQ-FREECODECAMP-METADATA-TRANSCRIPTS` | PR #18216 (clean-base port; source PR #18207 closed as superseded): catalog sync, division queues/routes, weekly transcript readiness | Metadata workflow implemented in branch; no media/transcript download; approved transcript manifest and real Buddy evaluator missing |
| `SRC-CURRENT-2026-11-24-RESOURCES-01` | Add as many useful study resources as possible | `REQ-EXPAND-STUDY-RESOURCE-CATALOG` | PR #18214: 1101–1200 expansion; 100 resource pointers; Tolkien scholarly lane | 100 resource pointers cataloged; no bulk ingestion or blanket training approval |

#### Tolkien curriculum evidence and rights boundary

The Tolkien lane contains eight lessons covering philology, historical linguistics, comparative mythology, literary architecture, archival provenance, digital humanities, scholarly reception and a cited capstone. It uses catalog resources 1176–1189 and requires original learner-authored artifacts and rubric evidence. The Estate's published guidance identifies restrictions around text quotations, artwork, invented languages/scripts, public readings and derivative uses; the track therefore blocks copyrighted primary-text ingestion, audiobook/transcript downloads, protected-language/script reproduction, derivative generation from protected characters/settings/stories, and model-weight training. Unknown rights remain BLOCKED. See [Tolkien Estate guidance](https://www.tolkienestate.com/frequently-asked-questions-and-links/) and [Marquette Tolkien Collection guidance](https://www.db.mu.edu/library/archives/Mss/JRRT/about.php).

#### FreeCodeCamp first-run artifact evidence

The successful `generate-curriculum` job in workflow run **45432752067** uploaded artifact `buddy-bootcamp-study-artifacts` (artifact ID `14937879223`, SHA-256 `11ada2c43e1da84b9a9d4369357f9fe8505341ad8006ba1b8adc1ded62d98846`). The artifact contains four generated JSON files and reports:

- **1,741** FreeCodeCamp channel video metadata entries, with yt-dlp `2026.11.23`; upstream playlist count and observed entries both equal 1,741, with 0 null entries and 0 duplicate video IDs. The inventory is marked complete for metadata enumeration.
- **22** catalog topic categories; no video/audio/transcript payloads were downloaded.
- **65** division routes; every division can discover the shared catalog. Each division queue contains 30 candidate lesson references; queue status is not watched/studied evidence.
- **325** daily lesson-production slots (5 × 65); `created_lessons=0`, `validated_lessons=0`, and status `target_planned_not_completed`. All 325 slots are `queued_not_created`.
- Every queue item remains `rights_status=review_required`, `transcript_ingestion_allowed=false`, and `training_eligible=false`.

The weekly transcript readiness job in the same workflow run produced artifact ID `14939004920`: status `blocked`, reason `approved_transcript_manifest_missing`, transcript_count 0, evaluated_count 0, due_count 0, coverage null. This is not a successful Buddy transcript evaluation; no transcript files or approved manifest exist in the main tree.

#### Dataset discovery counts from the current route artifact

The main dataset-routing artifact records 2,976 catalog dataset rows, 727 unique dataset candidates, 1,783 MasterBot-lane candidate rows across 65 routes. Every candidate remains `UNVERIFIED_DATASET_CARD_AND_TERMS_REQUIRED` and `DISCOVERY_ONLY_NOT_TRAINING_APPROVED`; 0 are rights-cleared or training-approved by this artifact. These are catalog counts, not datasets inspected, ingested, or trained on. The route generator was updated on the study-resource PR branch to rename the ambiguous `catalog_train_flag` to `source_catalog_train_hint` and explicitly emit `training_eligible: false`; the generated 1,783 candidate rows were updated with the same fail-closed meaning.

#### PR snapshot pointer

The 2026-11-24 PR metadata inventory is now persisted at `docs/engineering/pr-inventory-snapshots/2026-11-24.json`: 800 PRs, 77 open, 723 closed, 498 merged and 225 closed-unmerged. Every record is explicitly metadata-only; 0 have completed full forensic review. See `docs/engineering/PR_RECONCILIATION_LEDGER.md`.


#### Build-acceleration changes in the FreeCodeCamp branch

The FreeCodeCamp PR diff was reduced from 75,767 additions to 5,539 additions (92.7% fewer) by:
- removing the redundant 45,251-line generated division-queue snapshot from tracked source;
- keeping division queues and specialty route manifests as CI review artifacts;
- compacting the 1,740-row legacy catalog to one JSON line per video (27,174 lines to 2,095 lines);
- changing the runtime adapter to load the canonical catalog directly and validate completeness plus the 65-division registry, avoiding a required generated route file;
- enabling branch-scoped cancellation of superseded Bootcamp CI runs.

This is measured PR diff-size reduction only. No CI runtime or compute-cost improvement has yet been measured. The committed catalog remains partial (legacy 1,740 entries); the successful CI discovery artifact contained 1,741 entries, so runtime remains fail-closed until the refreshed complete inventory is committed.


### Markdown audit evidence refresh — 2026-11-24

The PR-branch Markdown audit artifact generated at 16:15 UTC on `docs/daily-audit-ledger-2026-11-24` reports 1,675 Markdown documents scanned, 11,938 actionable claim lines, 113 documents with missing path references, 1,588 without implementation references, 69 with implementation references but no test references, and 397 fixed-count claims requiring review. The main-branch baseline generated at 06:27 UTC reported 1,674 scanned documents, 11,916 actionable lines, 112 missing-path documents, 1,589 without implementation references, 68 with implementation but no test references, and 389 fixed-count claims requiring review. The 16:15 PR-branch report is the more recent snapshot, but the new FreeCodeCamp PR adds additional Markdown files and its audit check correctly detects stale generated files. Current exact scan coverage for the clean-base PR is therefore **not yet verified**; the 1,675 figure is the earlier audit branch's scan, not the final PR's.

The current audit check fails on the clean-base Bootcamp PR because these generated artifacts are stale against its Markdown changes:
- `config/generated/markdown-implementation-gap-audit.json`
- `website/data/markdown-implementation-gap-audit.json`
- `reports/MARKDOWN_IMPLEMENTATION_GAP_AUDIT.md`

The failure is a traceability/evidence refresh blocker, not proof that the new Markdown content is incorrect. The repository's audit workflow intentionally generates review artifacts on main and does not push them or create PRs automatically. No direct main write was attempted.

### Clean-base FreeCodeCamp integration

The original FreeCodeCamp PR #18207 (source head `80a0749cd8adfb5e67d4dc143d5612177a86e573`) was closed as superseded after all 33 changed paths were ported to PR #18216 from current main. The new PR's per-file blob SHA comparison confirmed **33/33 identical files**, with no missing or extra paths; it is 33 commits ahead and 0 behind main. PR #18216 remains draft pending current-head CI, Markdown audit artifact refresh, and the approved-transcript/evaluator prerequisite.

The first clean-base Bootcamp CI run exposed a test-fixture omission (`video_count`) in the direct-catalog runtime test. The fixture was corrected in head commit `028f3d0c3138e66a9cd54280cc81ba1b7c463083`. The subsequent `generate-curriculum` job passed **67/67 focused tests**: catalog 8/8, division queues 7/7, runtime routes 14/14, cleanup 4/4, permission worker 8/8, daily plan 3/3, original lesson 5/5, learning evidence 6/6, weekly report rules 4/4, and curriculum 8/8.
- Current study artifact: run 45436272080, artifact ID `14939999424`, SHA-256 `fe1064eef3a290be4ac97b926c57ca99aa33bd37326c52cac3f2a0e4dc4be4ab`. It verifies 1,741/1,741 metadata entries, 0 null entries, 0 duplicate IDs, 65 divisions, 30 candidate references per division, 325 daily slots, 0 created lessons and 0 validated lessons. The committed catalog remains a partial 1,740-row snapshot; the 1,741-row artifact has not been committed.
- Weekly transcript report artifact: `BLOCKED`, 0 transcripts, 0 evaluated, 0 due, null coverage, reason `approved_transcript_manifest_missing`.

These are test and artifact facts only. No Buddy transcript learning, transcript ingestion, model-weight training, or production deployment occurred.


### Current-head integration blockers on PR #18216

- Repository Test Matrix: 18 passed, 1 failed, 11 skipped. The only failure is the repository-wide static-site budget: 55.17 MiB versus a 52 MiB maximum. This PR does not modify `website/`; the largest current public data files include technology radar 9.109 MiB, DreamSearch index 3.352 MiB, fleet catalog 3.132 MiB, command-center capabilities 2.384 MiB and calculators 2.324 MiB. This is a baseline build-size blocker, not a Bootcamp regression.
- Buddy Markdown Implementation Gap Audit: fails because `config/generated/markdown-implementation-gap-audit.json`, `website/data/markdown-implementation-gap-audit.json`, and `reports/MARKDOWN_IMPLEMENTATION_GAP_AUDIT.md` are stale relative to the new Markdown files in this PR.
- CodeQL, Dependency Review, Workers build, Buddy benchmark smoke, Command Center data contract, Actions page tests, DreamCo Core Health and PR review manifest completed successfully. Broad benchmark lanes remain pending or also fail on the same deployment-cost gate.
- PR #18216 remains mergeable at GitHub level but not merge-ready; no merge or deployment was performed.


### Additional database and dataset engineering curriculum — 2026-11-24

The study-resource PR #18214 now includes a second specialized study track, `database-and-dataset-engineering`, with ten lessons:
1. relational modeling and normalization;
2. transactions, isolation and concurrency;
3. indexes, query plans and performance;
4. PostgreSQL/SQLite/Supabase/Firestore/Redis/DuckDB/Iceberg comparison;
5. Buddy read/write data-source routing;
6. keyword + vector hybrid retrieval;
7. dataset discovery and rights review;
8. dataset quality, splits and contamination;
9. dataset/model/run lineage;
10. synthetic-fixture routing/governance capstone.

It references the existing resource catalog (PostgreSQL, SQLite, Supabase, Firebase, Redis, DuckDB, Iceberg, Hugging Face Datasets, UCI, OpenML, Data.gov, corpus methodology and evaluation resources) and adds official docs for PostgreSQL full-text search, pgvector, Qdrant, OpenSearch and SQLite FTS5. It disables production DB access, live writes, production migrations, bulk dataset downloads, private/paid dataset ingestion and model-weight training. Unknown rights remain BLOCKED.

The study-resource validator now enforces 10 lessons, valid source IDs and all safety flags; a regression test checks the rights boundary. The Bootcamp workflow path filter and focused tests were extended to cover this track. The earlier run for PR #18214 passed 14/14 tests before this addition; the current head test run is pending.


### Candidate-backed daily lesson slots — 2026-11-24

The clean-base FreeCodeCamp PR #18216 now extends `tools/build_daily_lesson_plan.py` to accept the verified 65-division queue artifact. It assigns the top five candidate video metadata records to each division's five daily slots (325 total), preserving stable video IDs, title, URL, categories and priority score. Every candidate is forced to remain `rights_status=review_required`, `media_download_allowed=false`, `transcript_ingestion_allowed=false`, and `training_eligible=false`. Partial inventories, missing/duplicate IDs, and unsafe permission flags are rejected. The plan remains `queued_not_created`; it does not claim 325 authored lessons or any Buddy mastery. Synthetic regression fixtures verify 325 slots and the fail-closed boundary. Current-head CI run 45438151347 is queued; results are pending.


## Daily corpus refresh — 2026-11-26

### Current Project Library inventory

- Current recursive Library listing: **28 files** — 5 Markdown, 2 patch files, 10 ZIP archives, and 11 image/video assets. The earlier 2026-11-18/24 ledger recorded 30 files and 13 media assets; two media entries are absent from the current listing and their identities remain unresolved. Preserve the earlier snapshot as history; do not silently treat the difference as deletion.
- A Library semantic search for DreamCo transcripts, the Master Directive, patch/ZIP handoffs, Bootcamp learning, and product/automation ideas returned 7 relevant engineering artifacts and no further search cursor. The complete current Library metadata listing is 28 files. This does not enumerate all historical ChatGPT conversations.

### Verified duplicate relationships

| Logical source | Current verification |
|---|---|
| `Pasted markdown(1).md` + `Pasted markdown(2).md` | Byte-identical; 108,560 bytes; 7,374 lines; SHA-256 `6544cdfbbb11db0a0389b63a0f0c5ae0c5f903e95fc8470209f3dd294b3ab89e`. Keep both Library provenance records; process the unique content once. |
| `dreamco-unified.patch` + `dreamco-unified(1).patch` | Byte-identical; 935,399 bytes; SHA-256 `817c07ff73535569e95cc9aa58885ae3619404032f46a2514c63e89fee53ec19`. No hunk has been applied; full hunk-to-main comparison remains pending. |
| `Pasted markdown.md` + `chat-notes.md` inside `dreamco_codex_handoff.zip` | Byte-identical; 82,975 bytes; SHA-256 `be2bc6e6dac643c0bc84a3580297016a38b6667c960330e224f5a69055fb7624`. Treat as one logical transcript with both source references. |

### ZIP integrity and version deltas

- All 10 current ZIP archives passed CRC validation. No absolute paths, parent-traversal entries, or symlinks were found. Extraction occurred only after path checks and into an isolated inspection directory. No archive was applied to the repository.
- Current central-directory entry counts: Bootcamp v2 11; v3 25; v4 18; v5 20; model-path bundle 7; scheduler bundle 7; v5 PR candidate 22; Codex implementation 144; Codex handoff 4; completion system 9.
- Bootcamp source deltas: v3 adds `model_router.py`, `source_policy.py`, and corresponding tests but also includes generated `__pycache__` bytecode; v4 adds `capability_manager.py`, `routing_policy.py`, and tests while removing bytecode caches; v5 adds `routing_evidence.py` and its test. Shared files were hash-identical where compared.
- The v5 PR candidate contains the same eight source/test files as v5 under a nested review directory, plus README and PULL_REQUEST draft files. It is a packaging copy, not a distinct implementation. The supplied local-test claims remain historical artifact claims and were not rerun in this pass.
- The 144-entry Codex implementation archive is an offline reference bundle with generated division/operations material; the 9-entry completion-system archive and the model-path/scheduler bundles received manifest/integrity inspection only. Selected Bootcamp source files were read, but no archive received a complete code/security/dependency review.

### Conversation and requirement coverage

- The existing conversation registry still contains CHAT-01 through CHAT-15 and 210 D01-D14 pairs; it explicitly does not establish the total number of DreamCo project conversations.
- A personal-context search surfaced 4 relevant prior-conversation clusters, but their overlap with the existing 15 CHAT entries is unresolved and complete transcript/message locators were not available. Do not create new CHAT IDs or claim a complete chat inventory from these summaries.
- `Pasted markdown.md` remains a 644-line historical transcript previously read for major topics. The 7,374-line Master Directive copies are exact duplicates, but full requirement-by-requirement extraction remains incomplete. The 1,566-line unified patch copies are exact duplicates, but every hunk still needs comparison against main and open PRs.
- `BUDDY_BOOTCAMP_PR_DRAFT.md` remains explicitly NOT OPENED / NOT PUSHED and holds branch creation pending deployment-isolation verification. `PULL_REQUEST.md` remains a draft, not an opened PR; its stated local test totals are not live repository, provider, device, training, or production evidence.
- No private Library transcript, Gmail body, personal email, credential, or third-party personal data was used as model-training data. No model-weight training or private-source ingestion occurred.

### Remaining corpus blockers

1. Reconcile the two media assets absent from the current 28-file listing against the historical 30-file snapshot.
2. Complete the 311-section Master Directive requirement extraction and stable DCR mappings; retain both duplicate source IDs.
3. Compare all 1,566 patch lines/hunks against current main and every relevant open PR before any selective port.
4. Complete code/dependency/security review of the ZIP contents; preserve the version deltas without applying whole archives.
5. Enumerate full historical DreamCo conversation transcripts and message locators beyond the 15-entry registry; total conversation count remains UNKNOWN.
6. Map each extracted user-authored requirement to current code, test, issue, PR, commit, benchmark, Pages page, and explicit lifecycle status.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/datasets/database_router.py](../../buddy/datasets/database_router.py); focused test: [tests/test_buddy_database_router.py](../../tests/test_buddy_database_router.py).
- Component: [buddy/datasets/hub.py](../../buddy/datasets/hub.py); focused test: [tests/test_bootcamp_dataset_hub_bridge.py](../../tests/test_bootcamp_dataset_hub_bridge.py).
- Component: [buddy/datasets/hub.py](../../buddy/datasets/hub.py); focused test: [tests/test_buddy_dataset_hub_connections.py](../../tests/test_buddy_dataset_hub_connections.py).
- Component: [buddy/datasets/hub.py](../../buddy/datasets/hub.py); focused test: [tests/test_buddy_dataset_hub_runtime.py](../../tests/test_buddy_dataset_hub_runtime.py).
