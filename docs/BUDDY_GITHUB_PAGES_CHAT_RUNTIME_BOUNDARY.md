# Buddy GitHub Pages and Live Chat Runtime Boundary

**Status:** The 100-view interface gallery and local planning preview are testable on GitHub Pages. Real model chat is available only when Buddy is served from its authenticated backend origin with the local inference runtime configured.

## What GitHub Pages can test

- Buddy page shell, navigation, and responsive layout.
- All 100 manifest-driven interface presets.
- Search and category, sensory-mode, persona-support, and work-context filters.
- Theme and active-view persistence across reloads.
- Local specialist matching and task-packet preview.
- Accessibility labels, layout behavior, and static documentation links.

The GitHub Pages preview intentionally does not make an LLM request. It labels the output as a local routing/plan preview. It does not claim a model answered, a provider was called, repository code ran, or a task executed.

## Live chat on the authenticated backend

When Buddy is served from the backend origin, the browser uses the existing authenticated conversation APIs to list/create/restore conversations and send a streaming message. Server-side OAuth identity, owner-scoped PostgreSQL storage, and same-origin write checks remain enforced.

The one-shot and streaming server routes share the loopback-only Ollama adapter. The old fixed OpenAI chat path is not used. Live chat requires a configured backend-local Ollama runtime and saved preferences that explicitly accept an unbenchmarked local model by setting the minimum quality floor to zero. A nonzero floor fails closed until signed benchmark evidence exists.

## Local backend configuration

Set these values in the backend process environment only:

```bash
LOCAL_MODEL_BASE_URL=http://127.0.0.1:11434/v1
LOCAL_MODEL_ID=qwen2.5-coder:7b
LOCAL_MODEL_ALLOWED_MODELS=qwen2.5-coder:7b
LOCAL_MODEL_REVISION=sha256:<64-hex-digest>
LOCAL_MODEL_CONTEXT_TOKENS=32768
LOCAL_MODEL_MAX_OUTPUT_TOKENS=2048
```

The model ID must be exactly allowlisted and present in the live Ollama inventory. The SHA-256 digest must match the loaded model's actual `/api/tags` digest. Set the context window from the model's actual metadata; the example value is not a claim about any installed model. The endpoint is restricted to loopback; the browser never contacts Ollama directly. Do not place credentials or these backend settings in GitHub Pages assets.

On the authenticated backend origin, open `models.html?backend=1` to load and save private preferences. Select the local/open-weight route and provider Ollama. Set the minimum quality floor to zero only if you accept an unbenchmarked model. GitHub Pages uses local-only shortlist controls and cannot save the private preference or reach the backend runtime. The adapter conservatively estimates prompt tokens, drops oldest history before sending, preserves the system prompt and newest turn, and blocks if the remaining prompt exceeds the configured context budget. It does not silently truncate. The adapter does not claim the local model is open-source; exact license evidence is required for that strategy.

## Model and spending policy

- Never expose provider API keys in HTML, JavaScript, browser storage, Pages build artifacts, or query parameters.
- Never treat the label "Free" as evidence that local compute has zero cost. The adapter reports no provider API billing and leaves local compute/electricity cost unmeasured.
- No paid request without explicit approval for that request, a positive budget ceiling, current exact input/output pricing, and a usage receipt.
- No silent fallback from local/open-weight/custom choices to a paid frontier provider.
- Unknown model IDs, licenses, prices, context limits, data policies, and quality evidence fail closed.
- Frontier, council, open-source-only, and unsupported custom routes remain unavailable until their adapters and evidence are complete.

## Current capability status

| Capability | Status |
|---|---|
| 100 interface presets and client-side switcher | Implemented; exact-head CI pending |
| GitHub Pages UI preview | Testable; no model/provider call |
| Local specialist matching and task packet | Planning preview only |
| Authenticated conversation list/create/get | Wired to existing backend APIs |
| Authenticated streaming chat client | Wired to existing SSE API; safe Markdown and lightweight code-token highlighting |
| Tool execution, web browsing, repository writes, outbound actions | Not connected to this chat route; explicitly blocked from being claimed as executed |
| Local Ollama inference adapter | Implemented in server routes; loopback-only, digest-verified, configuration required |
| Model-specific quality gate | Fails closed unless benchmark evidence exists or owner sets floor to zero |
| Open-source license verification | Not yet complete |
| Frontier / Anthropic / Gemini / custom provider chat | Not production-ready; no silent fallback |
| Durable usage and cost ledger | Not complete; local compute cost unknown |
| 120-target routing conformance | Not complete |

## Next production gates

1. Run exact-head repository CI and fix every regression.
2. Verify the backend preference migration and database RLS in the target environment.
3. Configure a real local Ollama endpoint, exact allowed model ID, and matching digest; test one-shot and SSE chat on the backend origin.
4. Add signed benchmark and model license evidence.
5. Build the universal dispatcher and integrate additional providers with explicit approval and cost evidence.
6. Add durable usage/cost receipts, reconnect/replay, deletion, concurrency, and load tests.
7. Keep GitHub Pages as a static UI preview unless a same-origin authenticated backend deployment serves the chat API. Do not weaken same-origin/CSRF checks to make cross-origin chat appear to work.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/easy_github/buddy_easy_github.py](buddy/easy_github/buddy_easy_github.py)
- [buddy/easy_github/buddy_easy_github_test.py](buddy/easy_github/buddy_easy_github_test.py)
- [server/buddy-local-chat-adapter.ts](server/buddy-local-chat-adapter.ts)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/buddy-local-chat-adapter.test.ts](tests/buddy-local-chat-adapter.test.ts)
