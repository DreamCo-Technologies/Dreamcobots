# Buddy arena gateway endpoints

## Routes

### \`GET /api/buddy/arena/telemetry\`

- Requires a verified OAuth session.
- Reads only the generated privacy-safe projection at
  \`website/data/language-arena-leaderboard.json\`.
- Returns \`503 not_available\` when the artifact is missing, invalid, or
  explicitly reports no evidence.
- Labels the response \`generated_snapshot_not_live\`; it is not a live database
  connection and does not prove current execution or production readiness.
- Uses \`Cache-Control: no-store\`.

### \`POST /api/buddy/code/dispatch\`

- Requires a verified OAuth session and same-origin request.
- Validates a strict bounded request and rejects credential-like context keys.
- Resolves capability ownership from
  \`config/specialist-repository-registry.json\`; no second capability map is
  introduced.
- Requires a specialist to be implemented, runtime-verified, and at least
  sandbox-verified before considering dispatch.
- Requires per-request confirmation after those gates.
- Currently returns a fail-closed plan only. It never calls GitHub, starts a
  workflow, executes code, or claims that dispatch occurred.

## Why remote dispatch remains disabled

The current canonical specialist registry reports zero runtime-verified
repositories. The Rust specialist's new local entrypoint is in a separate PR
and its central authenticated receiver/signature contract is not yet integrated.
Remote dispatch remains blocked until a signed receiver envelope, dispatch
receipt verification, human approval evidence, and sandbox execution proof are
implemented and independently verified.

## Truth boundary

These routes are wired into the canonical Express gateway, but the telemetry
route is snapshot-only and the dispatch route is plan-only. Neither route
certifies the arena, a specialist repository, any of the 65 divisions, any of
the 120 model targets, or the full program as production-ready.
