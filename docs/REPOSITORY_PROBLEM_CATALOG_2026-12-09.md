# Dreamcobots Repository Problem Catalog — 2026-12-09

Repository: `DreamCo-Technologies/Dreamcobots`  
Snapshot: 2026-12-09 UTC  
Purpose: inventory every open GitHub issue and pull request, separate recurring CI noise from functional work, and preserve confirmed implementation blockers without claiming they are fixed.

## Inventory snapshot

| Inventory | Count |
|---|---:|
| Open issue records (excluding PRs) | 596 |
| Repeated Actions/mainline CI incident tickets | 467 |
| Other functional/feature issues | 129 |
| Open pull requests | 64 |
| Distinct CI incident title groups | 134 |

This is a complete issue/PR index from the GitHub open-state listing at the snapshot time. Functional categories are title-keyword groupings for triage, not a claim that every issue body has been independently reproduced. Repeated CI tickets are grouped by title with every issue number retained below.

## Confirmed cross-cutting blockers

1. **Production evidence is not complete:** latest readiness audit recorded 0/120 model-weight artifacts. No real model training or weight generation is claimed.
2. **Specialist fleet is incomplete:** the 15 standard specialist repositories do not yet have locally verifiable standard-adoption files. The GitHub connector available in this session does not expose repository creation, so missing repositories cannot be created through the current connected action set.
3. **Domain runtime coverage is incomplete:** 10 domain runtime configurations remain absent: DreamAffiliate, DreamAgency, DreamFoundry, DreamFranchise, DreamIntegrations, DreamLicensing, DreamRobotics, DreamSaaS, DreamStreaming, DreamTravel.
4. **Runtime truth remains gated:** owner-approved crosswalks do not prove implemented domain execution, live integrations, or production verification. Buddy must not route privileged work based solely on an ownership mapping.
5. **Global 211/government coverage is incomplete by nature:** use dated, jurisdiction-specific source adapters; never claim universal coverage or guarantee eligibility.
6. **Biomedical/genomics is educational/research only:** sequence provenance and licensing must be independently checked for query and reference inputs; no PHI/clinical decision support.
7. **Trading remains paper/replay-first:** no live broker execution or customer funds without separate authorization and risk controls.
8. **Security and supply-chain findings require their own evidence:** do not treat a subset of passing checks as a full security certification.
9. **Cloudflare and GitHub Pages are out of scope for this repair.** No deployment is being performed.

## Current repair PRs created in this work

- #19294 — mainline learning, training, crosswalk, resource-readiness, and CI contract reconciliation. Status must be read from the latest exact-head checks; not declared merge-ready until all required checks finish.
- #19295 — biomedical reference-sequence provenance, AUG translation, and curriculum IP-audit manifest handling. It is intentionally stacked on #19294 and must follow it.
- #19292 — manual-merge governance for dependency updates; still depends on the relevant base fixes.
- #19291 — 211/Bootcamp/genomics curriculum and taxonomy repair; merged into main before this snapshot's follow-on repair work.
- #19285 — documentation-only readiness audit; merged, not implementation.

## Functional and feature issue index

### models (7)
- #15251 — Audit and consolidate overlapping Buddy model, training, task, and provider systems before expanding backlog []
- #17174 — CHAT-15: Buddy OS universal model routing, customization, device intelligence and safe repository engineering [documentation, enhancement]
- #17796 — GOAL 6 — Hustle Bot Training, Marketplace Research & Ethical Freelance Workflows []
- #18627 — Implement evidence-producing 500-model benchmark runner (7,500 rows currently unverified) [enhancement, benchmark, production-readiness]
- #18632 — Build per-bot benchmark and evidence receipts before production promotion []
- #18991 — Replace Transformers-based core training with a native offline PyTorch/MLX Foundry runtime []
- #19289 — Build Buddy Runtime and DreamCo Model Foundry to compete with Ollama and Hugging Face [enhancement, security]

### government (9)
- #466 — Global Government Map: benchmark every discovered department, service, job and fiscal source []
- #7624 — Buddy Startup Factory: prototype-to-company + funding readiness [enhancement, buddy, startup, funding, vibe-coding]
- #18768 — [MR-FIX] PR #18753 trust and contract remediation []
- #18771 — [MR-FIX] PR #18765 trust and contract remediation []
- #18783 — [MR-FIX] PR #18772 trust and contract remediation []
- #18791 — [MR-FIX] PR #18790 trust and contract remediation []
- #18821 — [MR-FIX] PR #18798 trust and contract remediation []
- #18889 — [MR-FIX] PR #18888 trust and contract remediation []
- #19288 — Productionize Universal Opportunity & Civic Support Engine integration [enhancement]

### trading (2)
- #17789 — GOAL 2 — Buddy Hustle, Invention-to-Market, Work Enablement & Security []
- #19287 — Build Buddy as a full Pivex competitor: AI trading platform, prop evaluation, and multi-provider intelligence [enhancement, security]

### biomedical (9)
- #7258 — [CI][medium][workflow] Actions Health failure (f4e8515417b1) [ci-failure, severity:medium, ci:workflow]
- #7368 — [CI][medium][workflow] Actions Health failure (9435956f90d2) [ci-failure, severity:medium, ci:workflow]
- #8695 — Daily branch health [automation]
- #14355 — [CI][medium][workflow] Actions Health failure (6b1b6e1a6f67) [ci-failure, severity:medium, ci:workflow]
- #15806 — [CI][medium][workflow] Actions Health failure (3391e91256e2) [ci-failure, severity:medium, ci:workflow]
- #17171 — /buddy run branch_health_scan [buddy-command]
- #17782 — [CI][medium][workflow] Actions Health failure (2678ba0a76bb) [ci-failure, severity:medium, ci:workflow]
- #18631 — Connect Actions Health inventory to real runtime evidence for all 198 workflows []
- #19286 — P1: Harden biomedical reference-sequence validation after #19283 [bug, security]

### repos (8)
- #1 — file:///var/mobile/Library/SMS/Attachments/0a/10/5FC48206-A9C7-4D50-95CB-FB9CA1EBCFAE/DreamCo_GitHub_Repo.zip []
- #1013 — Superbot migration: rebuild repository around 45 Division Superbots []
- #1082 — Implement Buddy automatic bot onboarding and 46-division registry enforcement [architecture, superbot, buddy, automation]
- #16599 — Build verified AI studios, fleet economics and production readiness control center []
- #18904 — Repository recovery: prioritized PR merge queue and CI repair plan (2026-11-29) []
- #18905 — Global Code, Tool & Capability Knowledge Catalog with specialist task routing []
- #18918 — Establish DreamCo multi-repository language engineering network []
- #19279 — Production blocker: restore or create the 14 independent Buddy specialist repositories []

### runtime (10)
- #464 — Full System Certification: close every build, runtime, connection, speed and accuracy blocker []
- #1083 — Verify and enforce Buddy governance controls in runtime and CI [architecture, buddy, governance, security, testing]
- #1086 — Build Buddy Actions OS as mission-control execution surface [architecture, buddy, actions, execution, reliability]
- #1087 — Implement Buddy Action Memory and governed context retrieval [architecture, buddy, governance, actions, memory]
- #2893 — Unified Issue → Action → Agent Auto-Repair System [enhancement]
- #2894 — Buddy Control Tower: unified Issues / Actions / Agents dashboard [enhancement]
- #2895 — Green-by-Tonight Execution Window [enhancement]
- #17798 — GOAL 9 — DreamCo Continuous Parallel Execution, Daily Progress & Self-Building Engine []
- #18630 — Repair repository folder-audit failures and missing runtime package base []
- #19045 — runtime: implement the reviewed async chatbot session and provider architecture [enhancement]

### bootcamp (26)
- #1088 — Build Buddy Sandbox Bootcamp gain ingestion and evaluation pipeline [buddy, governance, sandbox, learning, evaluation]
- #1091 — Implement Buddy governed web learning and source ingestion fabric [buddy, governance, security, learning, web]
- #1092 — Build Buddy continuous web-learning and evidence refresh engine [buddy, governance, security, evaluation, web-learning, self-improvement]
- #1093 — Integrate Web Learning Source Set 02 into Buddy source adapters [buddy, security, web-learning, self-improvement, sources]
- #1094 — Materialize and connect Buddy 1000-target web curriculum [buddy, evaluation, web-learning, self-improvement, curriculum]
- #7419 — [CI][medium][workflow] Buddy Sandbox Bootcamp failure (df3a01e13818) [ci-failure, severity:medium, ci:workflow]
- #16582 — Implement verified hourly Buddy learning, evaluations and gated student-weight training (production hold) []
- #17664 — [CI][medium][workflow] Buddy Sandbox Bootcamp failure (bde34466bb1b) [ci-failure, severity:medium, ci:workflow]
- #17781 — [CI][medium][workflow] Buddy Sandbox Bootcamp failure (8d9bbe067455) [ci-failure, severity:medium, ci:workflow]
- #17786 — Build Buddy YouTube Study-to-Action Engine and reconcile 14-day GPT training curriculum [enhancement, learning, needs-triage]
- #17790 — GOAL 5 — Ontology Catalog, Learning Taxonomy & College-Style Course Marketplace []
- #17792 — [CI][medium][workflow] Buddy Sandbox Bootcamp failure (f45431282356) [ci-failure, severity:medium, ci:workflow]
- #17797 — GOAL 7 — Universal Code, Programming & Machine-Learning Learning and Build System []
- #17799 — GOAL 10 — DreamCo Industry Bootcamps, Hugging Face AI Task Academy & freeCodeCamp Coding Apprenticeship []
- #17800 — [CI][medium][workflow] Buddy Sandbox Bootcamp failure (6afbb64b68f0) [ci-failure, severity:medium, ci:workflow]
- #18131 — [CI][medium][workflow] Buddy Sandbox Bootcamp failure (035fc209fca0) [ci-failure, severity:medium, ci:workflow, status:new]
- #18139 — [CI][medium][workflow] Buddy Sandbox Bootcamp failure (9c9961d130ca) [ci-failure, severity:medium, ci:workflow, status:new]
- #18140 — [CI][medium][workflow] Buddy Sandbox Bootcamp failure (9c9961d130ca) [ci-failure, severity:medium, ci:workflow, status:new]
- #18141 — [CI][medium][workflow] Buddy Sandbox Bootcamp failure (98ef13d915d3) [ci-failure, severity:medium, ci:workflow, status:new]
- #18208 — [CI][medium][build] Buddy Sandbox Bootcamp failure (af68b30ddb2d) [ci-failure, severity:medium, status:new, ci:build]
- #18234 — [CI][medium][workflow] Buddy Sandbox Bootcamp failure (16e6773c8a28) [ci-failure, severity:medium, ci:workflow, status:new]
- #18235 — [CI][medium][workflow] Buddy Sandbox Bootcamp failure (3d7ea54f812e) [ci-failure, severity:medium, ci:workflow, status:new]
- #18236 — [CI][medium][workflow] Buddy Sandbox Bootcamp failure (0849cbd84cdc) [ci-failure, severity:medium, ci:workflow, status:new]
- #18884 — Build Buddy Bootcamp Universal AI University and Frontier Training Exchange []
- #19037 — bootcamp: restore CAP-001–CAP-300 source and reconcile GCAP division ownership [enhancement]
- #19042 — bootcamp: generate verified O*NET task snapshot and 65-lane division mappings [enhancement]

### other (55)
- #2 — Bots []
- #3 — Bots []
- #4 — More bots []
- #5 — Bots []
- #6 — Replit files []
- #7 — Debugg []
- #63 — Bots []
- #338 — Wordpress []
- #339 — Wordpress []
- #340 — Woocommerce []
- #363 — Add all this []
- #424 — Update []
- #425 — Update []
- #426 — Update []
- #427 — Buddy []
- #428 — Massive update []
- #448 — Master upgrade [builder-backlog, owner-approved, canonical]
- #465 — Legacy Bot Recovery + Run Everything: promote every valid recovered worker safely []
- #478 — Run Everything Now: repair current main blockers [automation]
- #1084 — Implement Buddy Universal Device Fabric adapters and capability discovery [architecture, buddy, security, devices, bluetooth]
- #1085 — Rebuild ActionsPage around Buddy Actions Engine [architecture, buddy, testing, actions, frontend]
- #1089 — Implement Buddy gain-to-production promotion engine [buddy, governance, reliability, learning, deployment]
- #1090 — Build Buddy frontier evaluation harness and regression suite [buddy, governance, testing, reliability, evaluation]
- #2835 — Flagship MVP: Build Your Own AI — beginner-first Personal AI Builder [enhancement]
- #2836 — Buddy Open Source Platform Certification — compete with GitHub across the full lifecycle [enhancement]
- #2892 — Buddy Reliability First: Certification Control Program [enhancement]
- #5124 — Production certification blockers — evidence-first readiness [security, testing, production]
- #6157 — Epic: autonomous 5,000+ issue triage, repair, verification and closure [automation, engineering, priority]
- #7257 — [CI][medium][workflow] Actions Page Gate failure (f84cca2a7b7e) [ci-failure, severity:medium, ci:workflow]
- #7369 — [CI][medium][workflow] Actions Page Gate failure (f4a475227559) [ci-failure, severity:medium, ci:workflow]
- #7421 — DreamCo failure root cause [a6f0bd9da43f927c]: Run Everything Now [ci-failure]
- #7711 — [CI][medium][workflow] Actions Page Gate failure (a98a3ab0a8e6) [ci-failure, severity:medium, ci:workflow]
- #7958 — DreamCo failure root cause [5447d4f14db76e01]: Full System Certification [ci-failure]
- #7967 — DreamCo failure root cause [6fbdce93d751223b]: Full System Certification [ci-failure]
- #8613 — DreamCo failure root cause [1abac0e60cfbc32d]: Run Everything Now [ci-failure]
- #9067 — DreamCo failure root cause [6d31ad3dfd92dc3f]: Full System Certification [ci-failure]
- #9841 — DreamCo failure root cause [73ebe053176aef03]: Engineering Gap Closure [ci-failure]
- #10024 — DreamCo failure root cause [df711fe3e5d1d76f]: Full System Certification [ci-failure]
- #12028 — DreamCo failure root cause [c087dfc3a30a058a]: Full System Certification [ci-failure]
- #12058 — DreamCo failure root cause [f04e17abad691a30]: Code Trust Gate [ci-failure]
- #12081 — Go-live checklist: Pages buttons, connectors, Buddy production gates [documentation]
- #15184 — [Ticket] []
- #15252 — Builder automation: extend existing task runner and three-queue control plane (no duplicate orchestrator) []
- #17172 — Project governance: track all DreamCo conversations with independent 14-item checklists [documentation, project-management]
- #17410 — PR backlog: ordered reconciliation, CI gate repairs, and merge readiness [documentation, ci]
- #17787 — Make Buddy the beginner-friendly AI discovery, comparison, and routing hub []
- #17788 — GOAL 1 — Build Buddy into DreamCo's complete AI operating system and routing hub []
- #17793 — [Buddy Auto-Repair] Human review required [automation]
- #17795 — GOAL 8 — Quantum Physics, Quantum-AI Research & Progressive Multi-Reality Simulation []
- #18033 — [Buddy Auto-Repair] Human review required [automation]
- #18206 — [CI][high][configuration] Buddy Preventive Engineering failure (e0d31bf83cca) [ci-failure, status:new, severity:high, ci:configuration]
- #18629 — Investigate Cloudflare Workers build failure on PR #18628 []
- #18863 — production blocker: enable main-branch ruleset and required CI checks []
- #18980 — [Buddy Auto-Repair] Human review required []
- #19041 — tests: restore OpenEnv offline CPU suite before relocating it [testing]

### security (3)
- #14208 — [CI][medium][dependency] Buddy Preventive Engineering failure (3b7ea4845c79) [ci-failure, severity:medium, ci:dependency]
- #17791 — GOAL 4 — Buddy Wi-Fi Sensing, Home Security & Privacy-Preserving Intrusion Awareness []
- #19035 — security: triage historical Gitleaks findings blocking mainline supply-chain evidence [security]

## Repeated CI incident index

- **Actions run <run> failed: Fleet runtime truth** (32): #18077, #18111, #18311, #18318, #18445, #18449, #18450, #18452, #18453, #18455, #18457, #18458, #18460, #18461, #18465, #18466, #18467, #18468, #18471, #18473, #18475, #18476, #18490, #18503, #18657, #18834, #18914, #18925, #19124, #19132, #19216, #19249
- **Actions run <run> failed: Buddy CI Safe Generated-Artifact Repair** (27): #18184, #18221, #18293, #18295, #18298, #18398, #18444, #18477, #18546, #18547, #18548, #18551, #18556, #18561, #18562, #18563, #18564, #18574, #19114, #19115, #19131, #19246, #19248, #19254, #19257, #19259, #19263
- **Actions run <run> failed: Deploy Buddy Website** (23): #17762, #18101, #18304, #18640, #18642, #18643, #18648, #18662, #18663, #18664, #18675, #18865, #18867, #18869, #18870, #18871, #18872, #18873, #18874, #18875, #18878, #18879, #19220
- **Actions run <run> failed: Code Trust Gate** (14): #18071, #18085, #18315, #18316, #18492, #18502, #18649, #18650, #18876, #19122, #19217, #19226, #19265, #19268
- **Actions run <run> failed: Production Readiness Evidence** (13): #17654, #18039, #18303, #18479, #18493, #18557, #18565, #18660, #18839, #18933, #19135, #19219, #19256
- **Actions run <run> failed: Buddy Bootcamp Curriculum** (13): #18451, #18454, #18456, #18463, #18470, #18472, #18480, #18488, #18491, #18501, #18549, #18877, #19119
- **Actions run <run> failed: .github/workflows/dreamco-model-foundry-kits.yml** (13): #18729, #18730, #18731, #18732, #18733, #18734, #18735, #18736, #18737, #18738, #18739, #18742, #18745
- **Actions run <run> failed: DreamCo Live Dashboard** (13): #14337, #14414, #18485, #18496, #18550, #18558, #18567, #18639, #18641, #18644, #18646, #18676, #18744
- **Actions run <run> failed: Full System Certification** (12): #17651, #17756, #18443, #18486, #18497, #18555, #18560, #18569, #18647, #18868, #19215, #19227
- **Actions run <run> failed: Repository Test Matrix** (10): #18121, #18232, #18312, #18741, #18913, #19214, #19225, #19247, #19260, #19264
- **Actions run <run> failed: Buddy Continuous Repair** (10): #18224, #18227, #18294, #18296, #18297, #18299, #18300, #18301, #19222, #19224
- **Actions run <run> failed: .github/workflows/actions-failure-watch.yml** (10): #7321, #7334, #18773, #18774, #18775, #18776, #18777, #18778, #18779, #18780
- **Actions run <run> failed: .github/workflows/deploy-buddy-pages.yml** (8): #18826, #18827, #18828, #18836, #18840, #18841, #18842, #18843
- **Actions run <run> failed: DreamCo Daily Research & Benchmark Control** (7): #17513, #17653, #18659, #18838, #18932, #19133, #19218
- **Actions run <run> failed: Buddy Preventive Engineering** (7): #18059, #18096, #18306, #18314, #18317, #18823, #19137
- **Actions run <run> failed: Buddy Open-Source Weekly Bootcamp** (7): #18308, #18459, #18464, #18474, #18499, #18552, #19116
- **Actions run <run> failed: Buddy Living AI and Technology Radar** (7): #18106, #18230, #18440, #18655, #18825, #18912, #18924
- **Actions run <run> failed: Buddy Fleet Health** (7): #11936, #11978, #18483, #18495, #18553, #18645, #18743
- **Actions run <run> failed: DreamCo 500-Model Benchmark System** (7): #17821, #17844, #18396, #18478, #18498, #18500, #18559
- **Actions run <run> failed: Buddy Fleet Execution Map** (6): #18462, #18484, #18489, #18504, #18661, #19258
- **Actions run <run> failed: Buddy Bootcamp Scheduled Curriculum Refresh** (6): #18446, #18658, #18835, #18915, #18927, #19250
- **Actions run <run> failed: DreamCo Core Health** (6): #18063, #18090, #18305, #18740, #19221, #19228
- **Actions run <run> failed: Run Everything Now** (6): #17758, #17771, #18441, #18481, #18494, #18566
- **Actions run <run> failed: DreamCo Auto-Ingest & Fast-Track Mastery** (5): #19052, #19120, #19123, #19130, #19136
- **Actions run <run> failed: Five-Minute Repository Health Audit** (4): #17112, #17168, #19252, #19269
- **Actions run <run> failed: Buddy Bot Manifest Refresh** (4): #18448, #18482, #18929, #19253
- **Actions run <run> failed: DreamCo Repository System Watch** (4): #18175, #18185, #18302, #19223
- **Actions run <run> failed: Buddy Learning Regression** (4): #7574, #14030, #18554, #19118
- **Actions run <run> failed: Keep Green** (4): #18056, #18083, #18307, #18824
- **Actions run <run> failed: Buddy Sandbox Bootcamp** (3): #17851, #17853, #19255
- **Actions run <run> failed: Safe fleet catalog refresh proposals** (3): #18442, #18656, #18781
- **Actions run <run> failed: Government Transparency Refresh** (3): #17336, #17352, #18439
- **Actions run <run> failed: Buddy Actions Test Lab** (3): #18082, #18114, #18313
- **Actions run <run> failed: Parallel Benchmark Gap Builders** (3): #18108, #18233, #18310
- **Actions run <run> failed: Actions Health** (3): #17985, #18016, #18309
- **Mainline CI failure: <run>** (2): #18822, #19284
- **Actions run <run> failed: Native Local Foundry Contract** (2): #19229, #19267
- **Actions run <run> failed: 65-division-readiness-audit** (2): #19149, #19266
- **Actions run <run> failed: DreamCo Division Mastery Engine** (2): #17805, #19262
- **Actions run <run> failed: DreamCo 55-Division Curriculum** (2): #18844, #19261
- **Actions run <run> failed: Division Owner Review Queue** (2): #18447, #19251
- **Actions run <run> failed: Repo Sentinel and FreeCodeCamp Delta Sync** (2): #18837, #18930
- **Actions run <run> failed: FreeCodeCamp Provisional Division Queue Tests** (2): #18469, #18487
- **Actions run <run> failed: Consolidation Integrity Gate** (2): #18229, #18231
- **Actions run <run> failed: Frontier Claim Trust Gate** (2): #18219, #18225
- **Actions run <run> failed: Buddy Markdown Implementation Gap Audit** (2): #18187, #18188
- **Actions run <run> failed: Buddy Pages Link Check** (2): #18088, #18120
- **Actions run <run> failed: Dependabot auto-merge** (2): #18092, #18116
- **Actions run <run> failed: Dependency Review** (2): #18072, #18094
- **Actions run <run> failed: Superbot Repository Inventory** (2): #18064, #18093
- **Actions run <run> failed: DreamCo PR Review Guardian** (2): #18054, #18089
- **Actions run <run> failed: Command Center Data Contract** (2): #18068, #18086
- **Actions run <run> failed: CodeQL Security Scan** (2): #18067, #18084
- **Actions run <run> failed: DreamCo PR Review Manifest** (2): #18066, #18081
- **Actions run <run> failed: Benchmark Tracker** (2): #18060, #18079
- **Actions run <run> failed: Issue Intelligence** (2): #18008, #18032
- **Actions run <run> failed: CodeQL - Code Quality** (2): #18010, #18031
- **Actions run <run> failed: Daily bot study scan** (2): #17995, #18024
- **Actions run <run> failed: Actions Page Gate** (2): #17998, #18013
- **Actions run <run> failed: Actions Failure Watch** (2): #13667, #18005
- **Actions run <run> failed: Evidence gate** (2): #17822, #17873
- **Actions run <run> failed: Buddy Failure Learning Regression** (2): #17809, #17812
- **Actions run <run> failed: Dependabot Updates** (2): #15180, #17431
- **Actions run <run> failed: Resource efficiency unit tests** (2): #17010, #17012
- **Actions run <run> failed: PR Recovery Engine** (2): #16738, #16742
- **Actions run <run> failed: Buddy Teacher Coverage Audit** (2): #16091, #16100
- **Actions run <run> failed: Open Source Evolution** (2): #15099, #15134
- **Actions run <run> failed: DreamCo Actions Command Center** (2): #15070, #15073
- **Actions run <run> failed: Problem Registry Evidence** (2): #15071, #15072
- **Actions run <run> failed: DreamCo Greenkeeper Root Cause** (2): #14958, #14959
- **Actions run <run> failed: Intelligent Issue Cleaner** (2): #13885, #14669
- **Actions run <run> failed: Codex Scan Only — Grok Work Orders** (2): #14537, #14599
- **Actions run <run> failed: Buddy Model Progress Center** (2): #9602, #13956
- **Actions run <run> failed: Compile Markdown Bots** (2): #11963, #13663
- **Actions run <run> failed: Grok Owner Systems** (2): #13017, #13040
- **Actions run <run> failed: Engineering Gap Closure** (2): #12861, #12905
- **Actions run <run> failed: Autonomous Systems Builder** (2): #12022, #12045
- **Actions run <run> failed: Build Updates Now** (2): #12023, #12041
- **Actions run <run> failed: Buddy Learning Proof** (2): #11607, #11970
- **Actions run <run> failed: Actions Failure Sweep** (2): #7601, #10155
- **Actions run <run> failed: Publish DreamCo AI Research Pages** (2): #9163, #9208
- **Actions run <run> failed: DreamCo Greenkeeper Orchestrator** (2): #8085, #8124
- **Actions run <run> failed: Buddy Continuous Learning Runner** (2): #7416, #7598
- **Actions run <run> failed: .github/workflows/dreamco-pr-review-guardian.yml** (2): #7406, #7408
- **Actions run <run> failed: Self Working System** (2): #7292, #7360
- **Actions run <run> failed: .github/workflows/buddy-sandbox-bootcamp.yml** (2): #7229, #7249
- **Actions run <run> failed: .github/workflows/issue-intelligence.yml** (2): #7231, #7247
- **Actions run <run> failed: Repository Scan Update** (2): #7232, #7246
- **Actions run <run> failed: .github/workflows/buddy-preventive-engineering.yml** (2): #7180, #7197
- **Actions run <run> failed: Benchmark Sandbox Manifest** (2): #4776, #6153
- **Actions run <run> failed: Benchmark Training Execution** (2): #4778, #6152
- **Actions run <run> failed: Benchmark Training Queue** (2): #4350, #6151
- **Actions run <run> failed: DreamCo Control Center** (2): #4343, #6145
- **Actions run <run> failed: Superbot Migration Ledger** (2): #4335, #6133
- **Actions run <run> failed: Buddy Navigation + Frontier Bootcamp** (2): #2687, #2689
- **Actions run <run> failed: Merchant Value Engine Check** (2): #820, #825
- **Mainline CI failure: c87a15a** (1): #19293
- **Mainline CI failure: 04e3b40** (1): #19290
- **Actions run <run> failed: Media Creator Pipeline** (1): #19230
- **Actions run <run> failed: Benchmark lessons daily** (1): #19134
- **Mainline CI failure: f5c9183** (1): #19127
- **Actions run <run> failed: DreamCo Training Worker Contract** (1): #19121
- **Actions run <run> failed: DreamCo Mainline Health Watch** (1): #19117
- **Mainline CI failure: 2abcfd0** (1): #19113
- **Actions run <run> failed: Offline Bootcamp IP Audit** (1): #19053
- **Actions run <run> failed: Buddy DreamCo Repository Learning** (1): #18931
- **Actions run <run> failed: Bootcamp Source Catalog Weekly Sync** (1): #18928
- **Actions run <run> failed: FreeCodeCamp Catalog Refresh** (1): #18926
- **Actions run <run> failed: Bootcamp Completion Stages** (1): #18866
- **Mainline CI failure: a5c0f48** (1): #18802
- **Mainline CI failure: 5d224fc** (1): #18800
- **Mainline CI failure: cbab55e** (1): #18794
- **Mainline CI failure: 2b8f7d4** (1): #18788
- **Actions run <run> failed: DreamCo Five-Stage Reverse Engineering Gate** (1): #18782
- **Actions run <run> failed: DreamCo 54M Artifact Contract** (1): #18677
- **Actions run <run> failed: Benchmark Gap Planner** (1): #18545
- **Actions run <run> failed: Benchmark Evidence Loop** (1): #18544
- **Actions run <run> failed: DreamCo Production Readiness Master List** (1): #18397
- **Actions run <run> failed: Buddy Safe Repository Repair** (1): #17680
- **Actions run <run> failed: Buddy Continuous Learning Planner** (1): #17639
- **Actions run <run> failed: Monthly list refresh** (1): #16566
- **Actions run <run> failed: Buddy In-House Capability Certification** (1): #15304
- **Actions run <run> failed: Buddy Production Evidence Preflight** (1): #15220
- **Actions run <run> failed: Human-Reviewed General Intelligence Evaluation** (1): #13979
- **Actions run <run> failed: Buddy 500 Model Governance** (1): #13670
- **Actions run <run> failed: buddy-benchmark-smoke** (1): #13345
- **Actions run <run> failed: Daily branch health and conflict team** (1): #8716
- **Actions run <run> failed: Buddy 65 MasterBot Training Lanes** (1): #7698
- **Actions run <run> failed: Copilot cloud agent** (1): #7599
- **Actions run <run> failed: MasterBot Routing Audit** (1): #7539
- **Actions run <run> failed: .github/workflows/repository-scan-update.yml** (1): #7190
- **Actions run <run> failed: .github/workflows/buddy-benchmark-smoke.yml** (1): #6331
- **Actions run <run> failed: Actions Page Debug** (1): #6155
- **Actions run <run> failed: Money OS Validation** (1): #946

## Open pull request index

- #467 — Expand Buddy universal benchmarks, revenue, workforce, government and sandbox systems — `agent/universal-human-business-government-expansion` → `main`
- #469 — Add DreamCo intelligence, continuous expansion, and 100-update research gate — `agent/dream-ai-company-library-intelligence` → `main`
- #474 — Repair Actions control center behavior and status truth — `agent/fix-actions-control-center` → `main` (draft)
- #476 — Publish every user-facing page on GitHub Pages and attach backend — `agent/github-pages-full-page-coverage` → `main`
- #682 — Add evidence-based model benchmark scorecard — `codex/model-benchmark-scorecard` → `main`
- #730 — DreamPayments + Buddy: merchant-first processing, O*NET bootcamp and evidence-driven agents — `codex/onet-buddy-bootcamp-actions` → `main` (draft)
- #830 — Buddy frontier growth + universal navigation platform — `codex/buddy-frontier-navigation-platform` → `main`
- #928 — feat: add DreamCo Money OS revenue integration — `feat/money-os-revenue-integration` → `main`
- #1961 — feat: standardize Buddy repository scan update reporting — `agent/repository-scan-update-comments` → `main`
- #3684 — feat: safely add 20 MasterBots to homepage architecture — `feat/65-masterbot-homepage-clean` → `main`
- #5123 — feat: publish DreamCo AI research portal and control-plane updates — `actions-control-plane-batch-01` → `main`
- #7973 — feat: Grok twin router + Build Updates Now pipeline — `feature/grok-twin-router` → `main`
- #8701 — Recovery systems: eight lanes, one incident bus — `grok/recovery-systems-20260919` → `main`
- #8702 — Build readiness + self-build/self-fix for every repository part — `grok/build-readiness-20260919` → `main`
- #8847 — Build the DreamCo inventions hub, specialist intakes and live Actions — `codex/inventions-hub` → `main`
- #8925 — Pages mirrors: Goals, desks, sources, learn, devices, OS — `grok/pages-mirrors-20260920` → `main`
- #12082 — Add personal Buddy setup and learning evidence; fix full-fleet certification — `codex/dreamco-personal-setup-learning` → `main`
- #13176 — Gate model routes on caller identity; make Buddy model selection allowlist-only (plan-model-access Path D) — `plan-model-access/route-gate-allowlist` → `main` (draft)
- #13195 — security(api): require auth on /api with small public allowlist (DRAFT for owner review) — `plan-closure/api-auth-middleware` → `main` (draft)
- #13278 — Bundle safe unmerged work: bot slugs, control plane, F0, deps — `safe-unmerged-bundle` → `main`
- #13889 — Connect existing bots to the proposal registry and add bounded fleet verification — `codex/proposal-registry-audit` → `main` (draft)
- #13901 — Add human-reviewed capability evaluation and approval console — `codex/human-reviewed-general-intelligence` → `main` (draft)
- #14014 — Consolidate Buddy runtime, training workbench and fail-closed evidence controls — `codex/consolidated-dreamco-completion` → `main` (draft)
- #14397 — pages: link eight orphaned product pages in nav and sitemap — `grok/pages-orphans-oct12` → `main`
- #14603 — evidence(hf): SST-2 Day-1 dual runs (acc 0.91055, claimable false) — `evidence/nlp-cls-sst2-20261013-main` → `main`
- #14668 — fix(ci): Evidence gate runs the existing Buddy OS unittest — `fix/evidence-gate-unittest-path` → `main` (draft)
- #14849 — fix(ci): regenerate pages feature audit for 223 pages (was 205) — `fix/ci-pages-feature-audit` → `main` (draft)
- #16913 — Add five-minute read-only repository health audit — `feat/five-minute-repository-audit` → `main`
- #17173 — docs: add independent DreamCo conversation checklists and master registry — `codex/per-conversation-tracking-20261108` → `main` (draft)
- #18211 — docs(audit): record 2026-11-24 DreamCo reconciliation — `docs/daily-audit-ledger-2026-11-24` → `main`
- #18887 — Add GPU scheduling, QLoRA and distillation control plane — `feat/foundry-gpu-distillation-control-plane` → `main`
- #18908 — Keep proposed curriculum files out of Buddy resource inventory — `fix/buddy-success-curriculum-inventory` → `main`
- #18916 — Register the separate C competition repository — `feat/separate-c-runtime-candidate` → `main`
- #18917 — Add Buddy global programming language and execution intelligence bootcamp — `feat/buddy-global-programming-language-bootcamp` → `main`
- #18920 — actions: bump github/codeql-action from 4.39.3 to 4.39.5 in the github-actions group across 1 directory — `dependabot/github_actions/github-actions-a170b3590c` → `main`
- #18937 — DreamCo Frontier v2: curriculum contracts and specialist registry — `feature/dreamco-production-frontier-v2` → `main`
- #18938 — Add fail-closed universal model family router — `feat/universal-model-foundry-router` → `main`
- #18943 — feat(ci): add PR Sentinel and controlled branch healer — `feat/pr-sentinel-controlled-healer` → `main` (draft)
- #18948 — feat(divisions): establish Golden Division Blueprint audit gate — `codex/golden-division-blueprint-foundation` → `main` (draft)
- #18951 — feat(divisions): add shared runtime and non-overwriting 65-division bootstrapper — `codex/golden-division-bootstrap-runtime` → `main` (draft)
- #18975 — feat(media): build consent-gated local Voice Studio Phase 2 — `feat/media-voice-studio-phase2-20261202` → `feat/cap11-consent-vault-phase1-20261201` (draft)
- #18978 — Secure Media Studio consent API, browser console and CAP-11 gate — `feat/media-studio-cap11-secure-api-clean` → `main` (draft)
- #18981 — Expand Buddy world knowledge, permissioned research, named avatars & speech — `feat/buddy-world-knowledge-culture-personality-20261202` → `main`
- #18992 — Add hardened offline executor for generated capability candidates — `feat/isolated-capability-executor-clean-20261202` → `main` (draft)
- #18993 — Integrate Markdown capability compiler with current builder and audit — `feat/markdown-capability-audit-integration-v2-20261202` → `main` (draft)
- #18995 — Connect 65-lane benchmark readiness to mastery orchestrator on current main — `feat/65-lane-benchmark-evidence-v2-20261202` → `main`
- #18996 — Add repository-wide implementation quality gate on current main — `feat/repository-implementation-quality-gate-v2-20261202` → `main`
- #18997 — Add isolated network-disabled capability execution on current main — `feat/isolated-capability-executor-v2-20261202` → `main`
- #19005 — Enforce full-weight 54M training jobs for all 65 divisions — `fix/enforce-independent-45m-training-runs-20261202` → `main` (draft)
- #19092 — docs: correct Buddy chat runtime audit after security merge — `docs/buddy-chat-runtime-audit-correction-20261203` → `main` (draft)
- #19096 — security: add redacted fingerprinted Gitleaks triage — `security/gitleaks-redacted-triage-20261203` → `main` (draft)
- #19097 — Buddy: add durable idempotent conversation turns — `sync/buddy-durable-turn-idempotency-mainline-20261203` → `main` (draft)
- #19098 — security(buddy): enforce PostgreSQL row-level isolation for conversations — `fix/buddy-conversation-postgres-rls-release` → `main` (draft)
- #19099 — feat(bootcamp): add 20 platform profiles and robotics curriculum gates — `feat/bootcamp-platform-profiles-and-robotics-track-20261203` → `main` (draft)
- #19100 — fix(training): block jobs without a separate holdout — `fix/fail-closed-training-holdout-and-test-split-20261203` → `main` (draft)
- #19102 — fix(foundry): repair training planner import on GitHub Actions — `fix/model-foundry-training-matrix-import-20261203` → `main` (draft)
- #19162 — fix(ci): repair media contracts and Python tooling dependencies — `fix/ci-media-and-python-tooling-20261206` → `main` (draft)
- #19207 — fix(ci): repair native trainer, command center auth, and R2 test regressions — `fix/mainline-ci-regressions-20261206` → `main` (draft)
- #19212 — deps: bump the npm-patch-minor group across 1 directory with 13 updates — `dependabot/npm_and_yarn/npm-patch-minor-9d2959f5c0` → `main`
- #19213 — fix: enforce evidence-backed Buddy learning promotion — `fix/learning-bridge-provenance-gate-20261207` → `main` (draft)
- #19243 — Enforce 120 independent model targets and repair production closure gates — `codex/repair-ci-syntax-and-closure-import-2026-12-08` → `main` (draft)
- #19282 — feat: expand Buddy 211 and government services, funding and contract automation — `feat/buddy-government-211-funding-automation-20261209` → `main` (draft)
- #19294 — fix: reconcile canonical learning mappings and full-weight model contract — `fix/mainline-learning-training-contracts-20261209` → `main`
- #19295 — fix(security): harden biomedical provenance and curriculum IP audit — `fix/biomedical-reference-sequence-provenance-20261209` → `fix/mainline-learning-training-contracts-20261209`

## Merge policy

- No PR is merged automatically by this work.
- No production deployment, secret change, branch-protection change, external account action, payment, bid, or application submission is performed.
- PR checks must be inspected at the exact head SHA. Stale green checks do not certify the current head.
- Repository-wide production closure is a promotion gate. On PRs it is reported as advisory so pre-existing global blockers do not prevent unrelated, tested code changes from being reviewed; the artifact still reports blocked production readiness.
- Branches with merge conflicts, stale base branches, missing required checks, or unresolved test failures remain **not merge-ready**.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/validate_specialist_repository_catalog.py](tools/validate_specialist_repository_catalog.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
