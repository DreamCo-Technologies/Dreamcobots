# Buddy Unified Autonomy Runtime

This implementation consolidates persistent background work, bot handoffs,
desktop interaction policy, meeting follow-up drafting, notifications and local
inference around the existing DreamCo governed runtime.

## Implemented software contracts

| Capability | Implementation | Verification |
|---|---|---|
| Durable task queue | `buddy/runtime/proactive_dot_daemon.py` | SQLite idempotency, leases, retries, cancellation, owner approval and worker ownership tests |
| Background worker loop | `ProactiveDotDaemon` | Bounded supervised worker loop dispatching due schedules before queue claims; service manager owns restart policy |
| Persistent scheduler | `buddy/runtime/proactive_scheduler.py` | SQLite-backed one-shot/interval schedules and idempotent event-trigger enqueue tests |
| Bot swarm | `buddy/orchestrator/bot_swarm_room.py` | Canonical bot allowlist, capability matching, owner-scoped rooms, handoff limits and evidence-verified JSON artifacts |
| Meeting copilot | `buddy/orchestrator/meeting_copilot.py` | Explicit participant consent, bounded transcript input, no raw transcript persistence, draft-only action items |
| Desktop action core | `buddy/desktop/skydive_engine.py` | Active-window scope, stale-focus invalidation, coordinate bounds, policy gate, dry-run default, emergency interrupt and post-action verification |
| Local model routing | `buddy/local/model_router.py` | Ollama and OpenAI-compatible local HTTP endpoints, loopback-only endpoint validation, bounded responses and no hosted fallback |
| Notification gateway | `buddy/runtime/notification_gateway.py` | Registered adapters only, policy decision and approval gate before delivery |

## Security and operating rules

- All queue records are scoped to an owner. Idempotency is unique per owner.
- Workers must own the active lease to heartbeat, finish or fail a task.
- Policy is checked both when a task is enqueued and immediately before execution. A policy upgrade to `REQUIRE_APPROVAL` returns the running task to the approval queue; a `BLOCK` decision terminates dispatch. Workers receive the task's stable idempotency key so downstream adapters can prevent duplicate effects.
- `BLOCK` is terminal; `REQUIRE_APPROVAL` does not become executable until the owner approves it.
- A queue entry is not authority to perform external effects. External actions still pass through the canonical `MasterFrontierEngine` and its signed, scoped, one-use approval records.
- Bot IDs and capabilities must be supplied from the canonical registry by the host. This module does not invent division or bot identities.
- Meeting transcript processing requires a host-supplied verifier for signed, one-use consent evidence bound to the owner, meeting, participant set and transcript digest. A caller-supplied boolean is not consent evidence. Extracted follow-ups are drafts and are never sent automatically.
- Notification channels must be explicitly registered and policy-approved. Every send, including an `AUTO_ALLOW` policy, requires the canonical signed, scoped, expiring, one-use `ApprovalGate` record. The gateway reports provider acceptance, not proof that a human read a message.
- Local model URLs must be HTTP loopback addresses. This router never routes to paid providers and never falls back to the internet.
- Desktop actions default to dry-run. Coordinates are valid only for the last observed active window. Focus changes invalidate the plan. Every non-dry-run action is delegated to the canonical `MasterFrontierEngine`; a boolean supplied by a caller is never treated as approval.
- Screen frames are passed to a deep planner only when a trusted host-supplied attestation verifier validates the actual local planner process/endpoint. A caller-supplied boolean is not accepted as local-runtime proof. Remote vision planning is blocked by default.
- Verified desktop trajectories reuse `buddy.learning.engineering_action_trace`; they are recorded only after explicit learning opt-in, a signed execution receipt, a trusted host evidence verifier, permission/rights/privacy review, an independent holdout ID and a correct independent reviewer label. Screenshots and typed text are not stored. Recording is separate from dataset export and weight training.
- Emergency interruption is cooperative inside the Python process. The native host must additionally bind an OS-level stop hotkey and ensure the capture/action loop honors it.

## Worker lifecycle and cancellation semantics

- `ProactiveDotDaemon.run_forever` is an implemented, stoppable polling loop. A host service manager must launch and supervise it; this PR does not install a launchd, systemd, or Windows Service definition.
- Queue cancellation is accepted only before a worker claims a task. A running handler is not force-killed or marked cancelled underneath its side effects; handlers that need mid-flight cancellation require a cooperative cancellation contract before that behavior can be enabled.
- `timeout_seconds` is persisted as a requested handler budget, not a hard thread-kill guarantee. Each registered handler must enforce its own provider/process timeout. Python cannot safely terminate an arbitrary in-process handler thread.
- Workers provide at-least-once execution after lease expiry or process failure. Handlers that perform effects must therefore be idempotent and must route external writes through the governed execution engine. Queue state alone is never proof that an external effect is authorized or completed.

## Native desktop and provider boundaries

The Python desktop core intentionally requires a host-supplied native backend implementing
`active_window` and `capture_active_window`. The separately configured
`MasterFrontierEngine` sandbox executor must provide the native `perform` and
`verify` path. This repository change does not claim that macOS
ScreenCaptureKit/Accessibility or Windows UI Automation drivers are installed, signed,
permission-granted or live-verified on a user's device. The native backend must enforce
OS permission prompts, single-window capture, notification masking, secure input
exclusions, focus identity and immediate stop behavior. A missing or incomplete
backend fails closed.

The same separation applies to voice capture and meeting providers: the host must supply
consented audio/transcript streams. The existing `buddy_os/server/duplex_gateway.py`
is a consent-aware JSON control channel, not a media transport; it explicitly reports
`NOT_IMPLEMENTED` for media. The repository module consumes bounded transcript
text; it does not claim a live Zoom, Google Meet or Microsoft Teams OAuth integration.

The local router supports actual Ollama `/api/chat` and OpenAI-compatible local
`/v1/chat/completions` HTTP interfaces, including MLX-LM servers configured to expose
that protocol. It does not install model weights, start a server, or claim that a model
is trained. The selected model and local server must be installed and independently
benchmarked on the target machine.

## Test

```bash
python -m compileall -q buddy/desktop buddy/local buddy/orchestrator/bot_swarm_room.py buddy/orchestrator/meeting_copilot.py buddy/runtime/proactive_dot_daemon.py buddy/runtime/proactive_scheduler.py buddy/runtime/notification_gateway.py
python -m unittest -v tests.test_buddy_unified_autonomy_runtime tests.test_buddy_meeting_notification tests.test_buddy_proactive_scheduler
```

The focused GitHub Actions workflow runs these checks on pull requests and manual
dispatch. A passing CI run proves the tested software contracts only. It does not
prove native device integration, 24/7 deployment, external channel connectivity,
or any of the 120 model training targets.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/runtime/proactive_scheduler.py](../../buddy/runtime/proactive_scheduler.py); focused test: [tests/test_buddy_proactive_scheduler.py](../../tests/test_buddy_proactive_scheduler.py).
