# CHAT-15 — Buddy OS — Universal AI Model Routing, Customization & Repository Engineering

**Project:** DreamCo Autonomous AI Ecosystem  
**Primary repository:** `DreamCo-Technologies/Dreamcobots`  
**System:** Buddy OS  
**Status:** Approved development direction; implementation and verification ongoing.

## Independent master checklist

- [ ] **D01** Consolidate every project conversation
- [ ] **D02** Create master requirements registry
- [ ] **D03** Audit all repositories and branches
- [ ] **D04** Reconcile all open pull requests
- [ ] **D05** Find duplicate bots and implementations
- [ ] **D06** Resolve outstanding CI failures
- [ ] **D07** Complete Buddy OS
- [ ] **D08** Enable builder bot development workflows
- [ ] **D09** Validate all 45 divisions
- [ ] **D10** Implement 50 command centers
- [ ] **D11** Complete Buddy learning and benchmark system
- [ ] **D12** Connect monetization infrastructure
- [ ] **D13** Update and validate GitHub Pages
- [ ] **D14** Complete final integration testing

## Conversation-specific acceptance criteria

- [ ] **B01** Executive vision and capability boundaries
- [ ] **B02** Universal model routing hub and inspectable routing records
- [ ] **B03** Independent, reproducible model benchmarking and leaderboard
- [ ] **B04** Beginner and advanced model customization studio
- [ ] **B05** Device discovery, offline/LAN/hybrid connectivity and compatibility labels
- [ ] **B06** Buddy Bootcamp, Teach My Buddy, RAG versus actual training separation
- [ ] **B07** Universal Hugging Face model, dataset, Space, task and license discovery
- [ ] **B08** Frontend/backend management, local-first architecture and spending controls
- [ ] **B09** Specialist registry and multi-agent orchestration
- [ ] **B10** Repository inventory, requirement traceability, issue and PR organization
- [ ] **B11** Pull request safety, review gates, merge sequencing and rollback
- [ ] **B12** Cloudflare production deployment isolation and incident investigation
- [ ] **B13** Builder bot permissions, development workflows and evidence
- [ ] **B14** 50 functional command centers connected to real services
- [ ] **B15** Transparent cost, resource usage and budget enforcement
- [ ] **B16** Security, privacy, consent, retention and user control
- [ ] **B17** Eight-phase development roadmap and release sequencing
- [ ] **B18** Definition of done, verification evidence and capability labeling
- [ ] **B19** Review the previously named candidate PRs without assuming they are merge-ready
- [ ] **B20** Cross-link this conversation to the existing 14-chat checklists without auto-completing them

## Required technical evidence

For each capability, record implementation paths, provider/model/version, configuration, license and data permissions, hardware/network assumptions, cost estimate and actual cost where available, tests and reproducible results, security review, failure/fallback behavior, limitations, related issues and PRs.

## Non-negotiable safety requirements

- No model is labeled best or verified without relevant independent benchmark evidence.
- Distinguish study, retrieval-augmented generation, and actual weight training.
- Respect dataset/model licenses, copyright, privacy, recording consent, and source access restrictions.
- Do not silently incur paid provider or infrastructure usage.
- Do not assume Wi-Fi means internet access or claim offline support without testing.
- Do not claim hardware compatibility without checking actual device capabilities.
- Do not merge unverified PRs or weaken CI/security gates.
- Investigate Cloudflare production deployment triggers and environment isolation before unrestricted repository writes, workflow dispatches, merges, or production deployment.
- Preserve authorization, branch protection, telemetry, audit logs, and rollback evidence.
- Keep simulated, unavailable, untested, and verified features visibly distinct.

## Candidate PR review queue

The following PR numbers were named in the source conversation as candidates for review, not certified as merge-ready: #15487, #16527, #15046, #14668, #15406, #14014, #13195, #15436, and #16600. Confirm existence, repository, current state, scope, conflicts, CI, security, deployment effects, and evidence before taking action.

## Traceability

- Source conversation: current DreamCo project conversation containing the Universal AI Model Routing, Customization & Repository Engineering Master Draft.
- Related master registry: [DREAMCO_MASTER_REQUIREMENTS_REGISTRY.md](../DREAMCO_MASTER_REQUIREMENTS_REGISTRY.md)
- GitHub issue: pending creation
- Pull request: to be linked to the existing documentation PR if scope and branch are compatible
- Implementation, test runs, and evidence: pending
- Blockers: Cloudflare production deployment isolation must be investigated before risky repository actions.

## Completion policy

Each checkbox remains open until its acceptance criteria are mapped to actual implementation and independently verified. Approval of this design authorizes development direction, not bypassing security or declaring work complete.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [server/buddy-local-chat-adapter.ts](server/buddy-local-chat-adapter.ts)
- [server/buddy-model-policy.ts](server/buddy-model-policy.ts)
- [server/buddy-model-preferences.ts](server/buddy-model-preferences.ts)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/buddy-local-chat-adapter.test.ts](tests/buddy-local-chat-adapter.test.ts)
- [tests/buddy-model-policy.test.ts](tests/buddy-model-policy.test.ts)
- [tests/buddy-model-preferences.test.ts](tests/buddy-model-preferences.test.ts)
