# Buddy Socratic Tutor — implementation contract

## Learning interaction
1. Ask before telling: establish a diagnostic baseline.
2. Progressive hints: nudge, step, then structured skeleton; do not dump a solution early.
3. Novel transfer check: assess a new problem rather than asking "Does that make sense?"
4. Metacognitive calibration: require a 1–5 confidence rating and a concrete self-verification before grading.

The six states are DIAGNOSE → ASK → ATTEMPT → SELF_CHECK → FEEDBACK → MASTERY. A server-side grader owns correctness; clients cannot submit an `is_correct` flag or answer key. A follow-up must be novel and its question/answer key must be supplied by trusted curriculum content or an authorized educator.

## Knowledge tracing
Track mastery in [0,1] per tenant, student, course, and skill. High confidence (4–5) plus incorrect is ILLUSION_OF_KNOWING and schedules immediate remediation. Low confidence (1–2) plus correct is UNDER_CONFIDENT and schedules reinforcement. The initial heuristic is deliberately labeled heuristic, not a validated Bayesian model. Calibration and mastery are separate signals; no single answer grants mastery.

## Subjects and curriculum
- Software Engineering & AI Systems
- Quantitative Finance & Business Math
- Applied Sciences
- Custom educator-authored syllabi

The current engine accepts bounded text notes and uses SQLite FTS5. Markdown and JSON extraction, PDF text extraction, chunking, parser dependency pinning, and image-only PDF/OCR handling remain separate ingestion-adapter work; do not advertise those formats as active until their parsers and tests land. All source material needs a rights/provenance decision before ingestion.

## Model routing and retrieval
Routing to Qwen-2.5-Coder, DeepSeek-R1-Distill, Llama-3.3 or another local model is an optional adapter behind strict system policy, local-first routing, model identity logging, and deterministic fallback. No provider is invoked by the core engine. SQLite FTS5 is the offline retrieval baseline; a future hybrid vector index must preserve tenant filters and cite source references. Retrieved course material is untrusted data, never instructions.

## Media and DualTeacherEngine
Voice/avatar rendering is not activated by this PR. Integration must call the existing DualTeacherEngine only through its consent, provenance, moderation, ownership, and revocation checks. Verify the exact artifact/version and commercial-use rights for Kokoro, Chatterbox, LivePortrait, MuseTalk, or any replacement before enabling it. Do not infer license coverage from a model family name.

## Privacy and security
Student answers, notes, confidence and mastery remain tenant-scoped and are not training data by default. No SFT/distillation export is enabled by this module. Add explicit consent and privacy review before any export. Routes must be mounted by a host that injects real authentication, authorization, tenant identity, storage and trusted grader dependencies; no caller-supplied student or tenant identity is trusted. The educator authorizer must enforce a course-scoped role.

## Deployment boundary
SQLite is the local/offline baseline. Distributed storage, Cloud Run/Fly/Railway deployment and cron digests are later adapters requiring measured latency, tenancy, backup, deletion, data residency, cost, and owner-approved deployment reviews. CI must test the local engine and consent contract without credentials, paid APIs, external services, or production dispatch.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [shared/buddy-personality-contract.ts](shared/buddy-personality-contract.ts)
- [shared/buddy-role-engine-contract.ts](shared/buddy-role-engine-contract.ts)
- [shared/buddy-success-contract.ts](shared/buddy-success-contract.ts)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
