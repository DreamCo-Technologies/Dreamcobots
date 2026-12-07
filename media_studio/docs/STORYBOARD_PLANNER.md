# Creator Studio Storyboard Planner

## Scope

The storyboard planner turns a customer brief and production settings into a
validated, typed scene graph. It is a planning boundary only: it does not
render audio/video, approve model licenses, authorize identity use, or publish
content.

## Contract

- Schema version: `dreamco.storyboard.v1`
- Natural-language classification accepts the canonical Creator Pipeline production catalog; this is planning support, not proof that a matching renderer is installed.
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

The service is provider-injected and has deterministic contract tests. A Buddy natural-language facade now classifies every canonical Creator
Pipeline production type, preserves caller-selected free-form music genres, and
uses bounded phrase matching for common creative formats. The authenticated
`POST /api/buddy/creator/plan` route exists in the router factory and requires
a trusted principal, an injected planner, and a trusted asset-ID resolver for
selected identity assets.

`BuddyStoryboardProvider` adapts Buddy's governed model-serving layer, but paid
provider calls require an explicit approval ID and are limited to public-classified
briefs. Sensitive/private briefs require a separately approved local provider.
The router factory is not mounted into the customer Express application, no
production provider configuration is committed, and plans are not yet persisted
as part of durable creator jobs. A host integration must mount through real
authentication, configure an approved provider, persist the validated storyboard
with the job, and test prompt-injection resistance and content policy behavior
before customer exposure.

No media generation, voice quality, or production-readiness claim follows from
a successful storyboard plan.
