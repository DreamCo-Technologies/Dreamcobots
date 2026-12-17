# Buddy Unified Autonomy Runtime

This implementation consolidates persistent background work, bot handoffs,
desktop interaction policy, meeting follow-up drafting, notifications and local
inference around the existing DreamCo governed runtime.

## Implemented software contracts

| Capability | Implementation | Verification |
|---|---|---|
| Durable task queue | `buddy/runtime/proactive_dot_daemon.py` | SQLite idempotency, leases, retries, cancellation, owner approval and worker ownership tests |
| Background worker loop | `ProactiveDotDaemon` | Bounded supervised worker loop; service manager owns restart policy |
| Bot swarm | `buddy/orchestrator/bot_swarm_room.py` | Canonical bot allowlist, capability matching, owner-scoped rooms, handoff limits and evidence-verified JSON artifacts |
| Meeting copilot | `buddy/orchestrator/meeting_copilot.py` | Explicit participant consent, bounded transcript input, no raw transcript persistence, draft-only action items |
| Desktop action core | `buddy/desktop/skydive_engine.py` | Active-window scope, stale-focus invalidation, coordinate bounds, policy gate, dry-run default, emergency interrupt and post-action verification |
| Local model routing | `buddy/local/model_router.py` | Ollama and OpenAI-compatible local HTTP endpoints, loopback-only endpoint validation, bounded responses and no hosted fallback |
| Notification gateway | `buddy/runtime/notification_gateway.py` | Registered adapters only, policy decision and approval gate before delivery |

## Security and operating rules

- All queue records are scoped to an owner. Idempotency is unique per owner.
- Workers must own the active lease to heartbeat, finish or fail a task.
- Policy is checked both when a task is enqueued and immediately before execution.
- `BLOCK` is terminal; `REQUIRE_APPROVAL` does not become executable until the owner approves it.
- A queue entry is not authority to perform external effects. External actions still pass through the canonical `MasterFrontierEngine` and its signed, scoped, one-use approval records.
- Bot IDs and capabilities must be supplied from the canonical registry by the host. This module does not invent division or bot identities.
- Meeting transcript processing requires explicit participant consent. Extracted follow-ups are drafts and are never sent automatically.
- Notification channels must be explicitly registered and policy-approved. The gateway reports channel acceptance, not proof that a human read a message.
- Local model URLs must be HTTP loopback addresses. This router never routes to paid providers and never falls back to the internet.
- Desktop actions default to dry-run. Coordinates are valid only for the last observed active window. Focus changes invalidate the plan. Every non-dry-run action requires backend verification.
- Emergency interruption is cooperative inside the Python process. The native host must additionally bind an OS-level stop hotkey and ensure the capture/action loop honors it.

## Native desktop and provider boundaries

The Python desktop core intentionally requires a host-supplied native backend implementing
`active_window`, `capture_active_window`, `perform` and `verify`. This repository
change does not claim that macOS ScreenCaptureKit/Accessibility or Windows UI Automation
drivers are installed, signed, permission-granted or live-verified on a user's device.
The backend must enforce OS permission prompts, single-window capture, notification
masking, secure input exclusions, focus identity and immediate stop behavior. A missing
or incomplete backend fails closed.

The same separation applies to voice capture and meeting providers: the host must supply
consented audio/transcript streams. The repository module consumes bounded transcript
text; it does not claim a live Zoom, Google Meet or Microsoft Teams OAuth integration.

The local router supports actual Ollama `/api/chat` and OpenAI-compatible local
`/v1/chat/completions` HTTP interfaces, including MLX-LM servers configured to expose
that protocol. It does not install model weights, start a server, or claim that a model
is trained. The selected model and local server must be installed and independently
benchmarked on the target machine.

## Test

```bash
python -m compileall -q buddy/desktop buddy/local buddy/orchestrator/bot_swarm_room.py buddy/orchestrator/meeting_copilot.py buddy/runtime/proactive_dot_daemon.py buddy/runtime/notification_gateway.py
python -m unittest -v tests.test_buddy_unified_autonomy_runtime tests.test_buddy_meeting_notification
```

The focused GitHub Actions workflow runs these checks on pull requests and manual
dispatch. A passing CI run proves the tested software contracts only. It does not
prove native device integration, 24/7 deployment, external channel connectivity,
or any of the 120 model training targets.
