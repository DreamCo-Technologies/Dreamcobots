# Creator Studio Storyboard Planner

## Scope

The storyboard planner turns a customer brief and production settings into a
validated, typed scene graph. It is a planning boundary only: it does not
render audio/video, approve model licenses, authorize identity use, or publish
content.

## Contract

- Schema version: `dreamco.storyboard.v1`
- Output: title, logline, script, optional original lyrics, scenes, shots, music cues and production notes.
- Scene and shot IDs must be unique.
- Shot durations must reconcile with scene durations; scene durations must
  reconcile with the requested runtime within a small rounding tolerance.
- Text, list sizes, scene count, shot count and runtime are bounded.
- Provider failures and missing providers fail closed.
- Clients may submit asset selection IDs, but the API must resolve them through
  an authenticated trusted-asset resolver. Clients cannot submit trusted asset
  IDs directly. A storyboard mention is not consent; CAP-11 authorization and
  revocation must be rechecked by CreatorPipeline immediately before rendering.

## Integration status

The service is provider-injected and has deterministic contract tests. A Buddy
natural-language facade and authenticated `POST /api/buddy/creator/plan` route
are being added, but the router factory is not yet mounted into a production
customer API and no production LLM provider is wired.
A host integration must select an approved provider, enforce tenant isolation,
persist the validated storyboard with the job, and test prompt-injection
resistance and content policy behavior before customer exposure.

No media generation, voice quality, or production-readiness claim follows from
a successful storyboard plan.
