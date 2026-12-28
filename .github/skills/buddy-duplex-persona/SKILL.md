---
name: buddy-duplex-persona
description: Implement, test, or review Buddy conversational persona directives, interruption control, and consent-gated media identity bindings. Use when changing Buddy duplex conversation behavior or audiovisual integrations.
license: Proprietary
metadata:
  author: DreamCo Technologies
  version: "1.0"
---

# Buddy duplex persona workflow

## Required boundaries

1. Keep persona text and presentation directives separate from model inference and media transport.
2. Buddy must remain transparent about being an AI; never imitate a named person or third-party persona.
3. Do not treat a supplied identity ID or consent ID as proof of permission. Resolve custom voice and face embeddings through the existing ConsentVault and verify project scope, active status, signature, file integrity, and embedding kind.
4. Keep the current WebSocket control endpoint single-project and local/trusted-network only. Do not describe it as multi-tenant or as a working audiovisual stream.
5. Do not send credentials in URLs, logs, fixtures, or committed files.

## Implementation steps

1. Read buddy_os/persona/duplex.py, buddy_os/server/duplex_gateway.py, and media_studio/core/consent_vault.py before editing.
2. Preserve the bounded persona traits and strict event validation.
3. Add a focused regression test for every changed behavior, including denial paths.
4. Run pytest -q tests/test_buddy_duplex_persona.py and the relevant Buddy OS / media consent suites.
5. Verify GitHub Actions on the exact final commit and inspect failed job logs before changing code.
6. Keep media transport, live identity use, and production deployment unverified until separate integration evidence exists.

## Acceptance criteria

- Invalid trait values and malformed events fail closed.
- Barge-in stops active playback through an explicit cancellation callback.
- Custom voice/avatar bindings require the matching verified embedding from ConsentVault.
- The gateway refuses missing project authorization and does not claim to transport media.
- Documentation states what is implemented and what remains unimplemented.
