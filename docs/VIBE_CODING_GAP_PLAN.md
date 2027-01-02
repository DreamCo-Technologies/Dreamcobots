# Buddy vibe coding vs the leading hosted builder — honest gap plan

Date: 2026-12-31. Owner goal: Buddy's vibe-coding engine should compete with the leading hosted builder.
This is a gap plan, not a claim of parity. Stages use the master-brief ladder.

## Where Buddy stands today (verified in repo + live page)

- Prompt -> multi-file plain HTML/CSS/JS app, streamed, with continuation and retry
  (`website/app-builder-core.js`: build/stream/readFiles). Stage: Tested.
- Sandboxed live preview, runtime error capture, one-click/auto fix loop, undo/redo,
  versions, code editor, starters that work with no model. Stage: Tested / Live-verified (starters).
- Model is bring-your-own: free OpenRouter models, local Ollama, or a custom
  OpenAI-compatible endpoint. The public page ships with **no model connected**, so a
  first-time visitor cannot generate anything until they connect one. Stage: Partial.
- Export: single-page download and zip. Publish pack (this change): zip plus GitHub
  Pages workflow, README and entry page, so a built app can go online free.
  Stage: Tested; live publish not yet verified end to end.
- Data: localStorage only. No server, database, accounts, payments, packages,
  collaboration, mobile build, monitoring, or hosted deployment.

## What it offers (public sources, Dec 2026)

Its current agent: prompt to full-stack app (front end, back end, PostgreSQL, auth)
with hosting, custom domains, autoscaling and monitoring included; agent tests its
own work in a browser and fixes issues; design canvas; parallel tasks; GitHub sync
and zip export; native iOS/Android path; collaboration (5-15 builders); 100+
integrations. Pricing: Core about $20/month, Pro about $100/month, plus effort-based
agent credits. Sources: the provider's own comparison and no-code builder pages (checked 2026-12-31).

## The gaps that decide competitiveness, in order

1. **Zero-setup generation.** The hosted builder works on first prompt; Buddy asks for a model
   connection first. Fix options, owner decision required because each has cost:
   (a) hosted model gateway with per-user budgets and abuse limits (paid usage),
   (b) free-tier gateway with strict caps, (c) keep BYO and make connect one tap.
   Owner decision 2026-12-31: keep bring-your-own model, make connect one tap. Implemented: the Build button becomes 'Connect free model & build', goes straight to OpenRouter sign-in, keeps the request, and starts building automatically on return. Revisit a hosted gateway only if connect drop-off proves to be the blocker.
2. **Publish in one click.** Publish pack closes the export gap; one-click needs a
   hosting target (GitHub Pages via user OAuth, or DreamCo hosting) and a live URL
   returned in-page. No secrets in published files; owner approval before any deploy.
3. **Backend starter.** Generated apps need data that survives devices: an optional
   hosted key-value/table API with per-app isolation, auth, and row-level rules,
   generated alongside the front end. This is the largest build; split into lanes:
   API + isolation tests, auth, builder prompt/rules, migration/export.
4. **Self-test loop depth.** Buddy captures preview errors and fixes once; the hosted builder
   tests in a real browser. Add scripted click-through checks of generated apps
   (forms, buttons, persistence) with pass/fail evidence before "done".
5. **Project continuity.** GitHub sync (import/export repo), shareable project links,
   and collaboration. Export exists; sync and sharing do not.
6. **Design iteration.** Visual variants/canvas and screenshot-guided edits.
7. **Mobile.** PWA packaging first (installable, offline) before native claims.

## Buddy's real advantages to keep

- Free and offline-capable paths (Ollama, starters, deterministic tools); no credit meter.
- Code is plain files the user owns; export is not locked in.
- Honest readiness labels; sandbox keeps generated code away from the site.
- Clean-room reverse engineering and the 120-specialist Buddy ecosystem around it.

## Lane assignments (master-brief rules: one owner, one branch, evidence handoffs)

- Muse: publish pack + this plan (done in this PR); self-test loop spec.
- Claude: PR queue/merges; backend starter design review.
- Codex/Antigravity/Grok: one lane each from gaps 3-6 after owner picks gap 1 option.
- Owner decisions: hosted-model budget, hosting target, backend provider, pricing.

## Acceptance bar for "competes with the leading hosted builder"

A new visitor, no setup, can: describe an app, watch it build, use it in preview,
fix it by chatting, publish to a live URL, and reopen it later with data intact —
each step evidenced live, with costs shown before any paid usage.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [website/app-builder-core.js](../website/app-builder-core.js); focused test: [tests/buddy-app-builder.test.mjs](../tests/buddy-app-builder.test.mjs).
