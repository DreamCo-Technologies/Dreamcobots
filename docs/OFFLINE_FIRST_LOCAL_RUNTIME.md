# Offline-first local bot runtime

Set the environment before running local verification:

```bash
export OFFLINE_MODE=1
export PYTHONPATH=.
python scripts/scan_nested_divisions.py
python scripts/run_all_bots.py --dry-run
ruff check .
pytest -v
```

The commands above read local manifests and source files. They do not call webhooks or remote model providers. `core.offline_alerts.record_alert` appends JSONL events to `logs/alerts_offline.jsonl` and never attempts a remote delivery. Remote alert delivery is deliberately not implemented in this offline adapter.

## Run one offline bot cycle

```bash
OFFLINE_MODE=1 PYTHONPATH=. python scripts/run_all_bots.py --report logs/offline_bot_run.json
```

The runner accepts only modules under `runtime.compiled_bots`, requires `autonomy_ceiling == "plan_only"`, and checks that the bot reports no live actions. It does not execute arbitrary manifest paths, write to external services, or start a persistent loop. The current checked-in manifest intentionally contains only the two compiled sandbox bots in `divisions/DreamArts/bots.json`; this is not a claim that the entire fleet is implemented.

## Optional local Ollama

By default the helper returns a deterministic offline fallback. To permit a local Ollama daemon while keeping remote networking disabled:

```bash
export OFFLINE_MODE=1
export OFFLINE_ALLOW_OLLAMA=1
export OLLAMA_URL=http://127.0.0.1:11434
export LOCAL_LLM_MODEL=llama3.2:3b
```

Only localhost / loopback HTTP endpoints are accepted. No cloud model fallback is used. Ollama must already be installed and the selected model already present locally.

## JSON evidence

`scripts/buddy_offline.py` executes the manifest audit, dry-run, and locally installed `ruff` / `pytest` commands once, writes `logs/buddy_offline_verification.json`, and exits. It does not remain open in a loop. It does not install packages; if `ruff` or `pytest` are missing, install them before entering the offline environment or skip those checks explicitly.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/bootcamp/local_first_orchestrator.py](buddy/bootcamp/local_first_orchestrator.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
