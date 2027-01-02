# Buddy local chat runtime setup

**Scope:** A local-only inference path for the authenticated Buddy backend. This is not a hosted provider router and does not make GitHub Pages perform inference.

## Requirements

- Ollama installed and running on the same host as the Buddy backend.
- Ollama bound to loopback only (for example, `127.0.0.1:11434`); do not expose the unauthenticated local inference port to the public internet.
- A locally installed model with a known exact model name and digest.
- Buddy's PostgreSQL model-preference migration applied and the authenticated backend running.

## Backend environment

Configure these variables in the backend process environment, never in website HTML, JavaScript, browser storage, or GitHub Pages secrets:

| Variable | Example | Purpose |
|---|---|---|
| `LOCAL_MODEL_BASE_URL` | `http://127.0.0.1:11434/v1` | Loopback-only Ollama OpenAI-compatible API |
| `LOCAL_MODEL_ID` | `qwen2.5:7b` | Exact installed model name |
| `LOCAL_MODEL_ALLOWED_MODELS` | `qwen2.5:7b` | Exact comma-separated backend allowlist |
| `LOCAL_MODEL_REVISION` | `sha256:<64-hex-digest>` | Exact Ollama digest required at runtime |
| `LOCAL_MODEL_CONTEXT_TOKENS` | `32768` | Context window copied from the exact model metadata; example only |
| `LOCAL_MODEL_MAX_OUTPUT_TOKENS` | `2048` | Optional output cap (128–4096; must leave the required input/safety margin) |

Retrieve the installed model's digest from the local Ollama tags endpoint:

```sh
curl --fail --silent http://127.0.0.1:11434/api/tags
```

Copy the digest for the exact model into `LOCAL_MODEL_REVISION`. Buddy checks the live `/api/tags` inventory on each inference request and rejects a missing model or digest mismatch. The adapter sends chat requests to the configured model only; it does not download or install models automatically. Input tokens are estimated conservatively from message size, oldest history is removed first, and the system prompt plus newest turn are preserved. If the prompt still exceeds the configured input budget, Buddy rejects it rather than silently truncating.

## User routing preferences

On the authenticated backend origin, open `models.html?backend=1` to load and save private preferences. Then choose:
- Strategy: **Open-weight / self-host first**
- Preferred provider: **Ollama** (or leave provider empty to use the one configured local endpoint)
- Exact model ID: leave blank unless it exactly matches the backend-configured model
- Minimum quality: **0** only if you explicitly accept that no signed, task-specific benchmark evidence is available yet

A nonzero quality floor correctly blocks this local route until the exact model revision has verified benchmark evidence. Setting the floor to zero is not a claim that the model passed a quality benchmark.

## Run and test

1. Start Ollama on the backend host and confirm the model appears in `/api/tags`.
2. Start Buddy's authenticated backend with the six environment variables above.
3. Sign in through the same-origin Buddy web app.
4. Set the routing preference as described above.
5. Send a short test message. The one-shot and streaming APIs should return a local model receipt containing model ID, revision, estimated input tokens, context budget, latency, and token usage when the local server reports it.
6. Confirm the receipt reports no provider API billing. Local hardware, electricity, and hosting costs are not estimated.
7. Run `node --import tsx --test tests/buddy-local-chat-adapter.test.ts` and the repository's `npm run test:governed` in CI.

## GitHub Pages boundary

The public GitHub Pages Buddy page remains an interface preview: it can test the 100 presets, filters, themes, and local browser UI, but it cannot call the authenticated backend's same-origin conversation APIs. For live chat, open Buddy from the authenticated backend origin (or a same-origin reverse-proxy deployment that preserves the OAuth session and CSRF protections). Do not put a backend URL, API key, or OAuth secret into the Pages client to bypass this boundary.

## Current limitations

- Only the loopback Ollama adapter is executable in this route. Frontier, Buddy-native, and other custom providers remain blocked until separately implemented and verified.
- This adapter is for chat completion, not tool/function execution, image, audio, or multimodal inference.
- The backend host must have Ollama installed. A remote deployment's loopback address refers to that server/container, not the user's laptop.
- Quality-floor zero is an explicit unbenchmarked opt-out; it must not be represented as certification or production-quality evidence.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [server/buddy-local-chat-adapter.ts](server/buddy-local-chat-adapter.ts)
- [tools/buddy_local_chat.py](tools/buddy_local_chat.py)
- [tools/buddy_local_bridge.py](tools/buddy_local_bridge.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/buddy-local-chat-adapter.test.ts](tests/buddy-local-chat-adapter.test.ts)
- [tests/test_buddy_local_bridge.py](tests/test_buddy_local_bridge.py)
