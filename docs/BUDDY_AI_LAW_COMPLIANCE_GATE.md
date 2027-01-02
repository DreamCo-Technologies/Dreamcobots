# Buddy AI Law & Compliant Monetization Gate

Status: implemented on an isolated PR branch; CI verification pending. Legal baseline: 2026-12-16. This is a software policy screen, not legal advice.

## Implementation
- buddy/compliance/ai_law_compliance_engine.py: versioned rule catalogue, scope-aware checks, evidence-gated consent, stable audit receipt.
- buddy/api/ai_law_router.py: /api/buddy/ai-laws/statutes, /playbooks, /audit.
- tests/test_ai_law_compliance_engine.py: positive, negative, and date-boundary tests.
- Router deliberately has no trusted consent verifier. Identity cloning stays BLOCKED until host wiring to the real ConsentVault verifies subject, modality, purpose, distribution scope, expiry, and revocation. Client booleans are not accepted as proof.
- Host must mount router behind existing authentication/authorization middleware. This change does not invent a new server entrypoint.

## Authorities included
| Authority | Scope and date |
|---|---|
| 2025 Wisconsin Act 69 / Wis. Stat. § 452.136(1m) | Effective 2027-01-01; qualifying technology alteration creates a false/misleading property impression. Not every AI use. |
| 2025 Wisconsin Act 34 / Wis. Stat. § 942.09 | Specified synthetic intimate representations and related conduct, not every likeness clone. |
| TAKE IT DOWN Act | Covered-platform valid notice/removal duties effective 2026-05-19; 48 hours and known identical copies. |
| TCPA / FCC 24-17 | AI voices covered by artificial/prerecorded voice rules; prior express consent generally required subject to exemptions; telemarketing has additional requirements. |
| FTC Act § 5 / 16 C.F.R. Part 465 | Deceptive and specified fake/false reviews are prohibited; no universal penalty amount hardcoded. |
| Texas H.B. 149 (TRAIGA) | Effective 2026-01-01; specific prohibitions, disclosures, and enforcement, subject to scope and exceptions. |
| EU AI Act (EU) 2024/1689 | Phased: GPAI from 2025-08-02; Article 50 generally from 2026-08-02; specified intimate/child sexual material prohibitions from 2026-12-02. |

## Deliberate corrections and exclusions
- No blanket legal claim that all unconsented face/voice cloning is illegal. DreamCo may apply a stricter product policy requiring verified consent.
- Wisconsin Act 34 is scoped to synthetic intimate representations and statutory elements.
- Wisconsin Act 69 is not effective until 2027-01-01 and does not require disclosure for every AI use.
- TAKE IT DOWN's 48-hour requirement is for covered platforms and valid notices, not every app.
- FCC consent types are distinguished. Both call-consent and covered telemarketing written-consent evidence must be independently verified by the host verifier; caller-supplied booleans or evidence IDs alone do not prove consent.
- Texas-targeted systems are routed to a specific TRAIGA applicability review rather than receiving automatic approval.
- EU obligations are phased and role/system dependent; C2PA is not asserted as universally required.
- California SB 942, AB 2013, NYC LL 144, Illinois AI Video Interview Act, and other state/local rules are excluded until each has a primary-source applicability review, effective date, scope, and tests.
- Penalty amounts are omitted when indexed or fact-specific.

## Production integration requirements
1. Mount the router in the canonical FastAPI app after confirming its factory and auth middleware.
2. Inject a real ConsentVault verifier; never trust a request-body boolean.
3. Call the gate before publication, paid campaigns, model sales, outbound AI calls, and media generation. An audit endpoint alone is not enforcement.
4. Persist full inputs, catalogue version, verifier result, timestamp, actor, product, and decision in the append-only evidence ledger.
5. Re-evaluate on rule updates, jurisdiction changes, capability changes, and effective-date transitions.
6. Require qualified counsel for uncertain, high-impact, employment, credit, housing, insurance, health, financial, and regulated professional workflows.

## Primary sources
- Wisconsin legal update: https://www.wra.org/news-updates/nov2026/ai-photo-editing-and-misleading-advertising/
- Wisconsin Governor, Act 34: https://content.govdelivery.com/accounts/WIGOV/bulletins/3f570c7
- Wisconsin Stat. § 942.09: https://law.justia.com/codes/wisconsin/chapter-942/section-942-09/
- FTC TAKE IT DOWN guidance: https://www.ftc.gov/business-guidance/resources/complying-take-it-down-act
- FCC Declaratory Ruling 24-17: https://docs.fcc.gov/public/attachments/FCC-24-17A1.pdf
- FTC reviews rule: https://www.ftc.gov/business-guidance/resources/consumer-reviews-testimonials-rule-questions-answers
- eCFR 16 C.F.R. Part 465: https://www.ecfr.gov/current/title-16/chapter-I/subchapter-D/part-465
- Texas H.B. 149: https://capitol.texas.gov/tlodocs/89R/billtext/html/HB00149F.htm
- EU AI Act timeline: https://ai-act-service-desk.ec.europa.eu/en/ai-act/timeline/timeline-implementation-eu-ai-act
- European Commission Article 50 FAQ: https://digital-strategy.ec.europa.eu/en/faqs/transparency-obligations-under-article-50-ai-act

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [server/buddy-model-route-gate.ts](server/buddy-model-route-gate.ts)
- [tools/check_buddy_distill_gate.py](tools/check_buddy_distill_gate.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/buddy-model-route-gate.test.ts](tests/buddy-model-route-gate.test.ts)
- [tests/test_check_buddy_distill_gate.py](tests/test_check_buddy_distill_gate.py)
