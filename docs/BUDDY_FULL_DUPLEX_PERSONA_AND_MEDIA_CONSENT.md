# Buddy Full-Duplex Persona and Media Consent

## Status

**Implemented scope:** bounded persona prompt/directive engine, deterministic conversation-control state machine, opt-in project-scoped WebSocket control endpoint, and ConsentVault-backed validation of custom identity embeddings.

**Not implemented:** microphone capture, speech recognition, audio chunk transport, Chatterbox synthesis, WebRTC, LatentSync/Wan rendering, lip-sync, video frames, real-time audiovisual synchronization, or production multi-tenant identity authorization. The endpoint reports NOT_IMPLEMENTED for media transport intentionally. A successful control-session test is not proof of a working voice/video call.

## Architecture and reuse

- Persona logic lives in buddy_os/persona/duplex.py; it has no model or media dependencies.
- The WebSocket control protocol lives in buddy_os/server/duplex_gateway.py and is mounted by buddy_os/server/app.py.
- Custom voice and face identities are validated through the existing media_studio.core.consent_vault.ConsentVault; no parallel consent database is introduced.
- ConsentVault validates project scope, owner-enrollment/revocation state, HMAC ledger integrity, and embedding file hashes. The gateway additionally requires the expected embedding kind.
- The WebSocket endpoint is single-project and requires both DREAMCO_DUPLEX_PROJECT_ID and DREAMCO_DUPLEX_WS_TOKEN. The token is supplied as an Authorization bearer header, never a URL query parameter.

## Configuration

Set these only in the trusted local runtime environment:

- DREAMCO_DUPLEX_PROJECT_ID: the one project authorized for this gateway process.
- DREAMCO_DUPLEX_WS_TOKEN: a high-entropy bearer token; never commit it or place it in browser URLs.
- DREAMCO_DUPLEX_ALLOWED_ORIGINS: comma-separated exact `http://` or `https://` origins for browser clients. A browser `Origin` is rejected unless it exactly matches this allowlist; wildcards and URL paths are not accepted. Native clients that omit `Origin` still require the bearer token.
- DREAMCO_VAULT_KEY: the existing ConsentVault HMAC key (minimum 32 bytes).
- Optional DREAMCO_CONSENT_VAULT_DB and DREAMCO_CONSENT_VAULT_DIR: existing vault locations.

Do not expose this single-project endpoint publicly or treat a shared bearer token as multi-tenant authentication. A future public service requires per-user authentication, owner binding, origin policy, rate limits, abuse controls, and explicit tenant isolation. The current bearer-header handshake is intended for native or server-side clients; the browser WebSocket API does not allow arbitrary Authorization headers. A browser client needs a separate authenticated HTTPS flow that issues a short-lived, single-use WebSocket ticket before a frontend can connect. That ticket flow is not implemented here.

## Control event protocol

Client-to-server JSON events:

- user_speech_start: signals barge-in; the controller invokes its registered playback-cancellation callback when present.
- user_listening_frame: supplies a bounded duration and an optional allowlisted cue; cues are presentation hints, not emotion recognition.
- assistant_draft: supplies trusted upstream draft text and returns a normalized text/expression/prosody directive.
- playback_finished: clears the speaking state.

The current gateway has no audio/video media channel. Do not send raw media in JSON or infer that a directive was played. A future media adapter must add explicit codec, framing, timestamps, backpressure, cancellation propagation, and end-to-end latency tests.

## Persona contract

- Buddy is always disclosed as an AI assistant; identity disclosure is not a user-configurable slider.
- Traits are finite, bounded values; invalid or non-finite values fail validation.
- The engine removes only a small set of generic leading praise phrases and does not rewrite the substance of the answer.
- The persona is original and should not imitate a named third-party persona, actor, or voice.
- User emotional state is not inferred from face or voice. Back-channel cues are optional presentation hints from explicit, allowlisted event metadata.
- Custom identity references are not accepted as proof of consent. The gateway resolves them through ConsentVault before the session is accepted.

## Verification

Run:

~~~bash
pytest -q tests/test_buddy_duplex_persona.py
~~~

Tests cover trait validation, AI disclosure, anti-sycophancy normalization, bounded cues, barge-in cancellation, interruption settings, consent embedding-kind checks, project-token fail-closed behavior, exact browser-origin policy, malformed/oversized event rejection, per-connection rate limiting, and the explicit non-media control protocol.

## Markdown and agent-instruction conventions

Repository documentation uses CommonMark-compatible Markdown and GitHub Flavored Markdown where GitHub-specific tables, task lists, or autolinks are useful. Follow [DreamCo Markdown and Agent Instruction Standards](engineering/MARKDOWN_AND_AGENT_INSTRUCTION_STANDARDS.md) for scalable folder organization, agent instruction boundaries, and documentation validation. Agent instructions use a dedicated SKILL.md with YAML frontmatter and progressive-disclosure references; do not turn ordinary architecture documentation into hidden executable policy. Documentation references are claims to verify, not operational evidence. The repository's Markdown-to-implementation gap policy remains authoritative.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/generate_buddy_local_media_catalog.py](tools/generate_buddy_local_media_catalog.py)
- [tools/generate_buddy_media_quality_lab.py](tools/generate_buddy_media_quality_lab.py)
- [website/data/buddy-local-media-engines.js](website/data/buddy-local-media-engines.js)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
