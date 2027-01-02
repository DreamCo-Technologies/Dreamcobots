# DreamCo model provider data governance

The OpenAI-compatible provider adapter now applies a data-classification ceiling before any network request.

- OpenAI adapter maximum: internal.
- OpenRouter adapter maximum: public until per-model and account-specific terms are reviewed; it also requires an explicit DREAMCO_OPENROUTER_ALLOWED_MODELS comma-separated allowlist.
- Confidential and restricted data are blocked by these hosted adapters.
- Provider output-training permission defaults to UNKNOWN. Inference results are not automatically added to training or distillation datasets.
- A request returns a correlation ID, provider/model identifiers, classification, token usage, latency, and an explicit training-use authorization boolean.
- Prompt and completion contents are not persisted by this adapter. Callers remain responsible for their own approved handling.
- Paid requests still require a per-request approval reference and credentials remain in environment secrets.
- Endpoints are fixed in code; caller-supplied base URLs are not accepted.

This contract does not verify provider terms, configure credentials, or prove live connectivity. A separate owner-reviewed provider terms record and live smoke test are required before a provider can be considered connected. Native Anthropic, Gemini, Bedrock, Hugging Face, and local runtime adapters remain separate implementations.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_dreamco_bootcamp_seed_data.py](tools/build_dreamco_bootcamp_seed_data.py)
- [shared/model-provider-sources.ts](shared/model-provider-sources.ts)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
