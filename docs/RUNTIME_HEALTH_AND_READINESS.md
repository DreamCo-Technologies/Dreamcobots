

## Owner-only GitHub actions

- GitHub write endpoints require either the signed-in OAuth identity matching the host-configured `OWNER_EMAIL` or a separate `OWNER_ACTION_TOKEN` bearer token from a trusted service client, plus a same-origin request. They are rate-limited and fail closed when neither owner credential is valid.
- The workflow-dispatch endpoint is restricted to the read-only `dreamco-live-dashboard.yml` workflow and its declared `module` choices. Arbitrary workflow names are rejected.
- Keep `OWNER_ACTION_TOKEN` separate from `OWNER_BILLING_TOKEN`; store both only as host-side secrets. Never place either value in browser code, logs, source files, or chat.
- `BUDDY_GITHUB_SYNC_ENABLED` remains false by default. If an owner explicitly enables GitHub synchronization, the sync target must remain a non-default branch; automated writes to `main` and `master` are rejected.
- Buddy routes that hold a person's own data (persona, memory, communication, devices, leads, model preferences) keep their per-user sign-in and same-origin checks; they do not require the owner. Owner access is required only for privileged actions: running code, repository writes, plugins, governance, and the financial, deal, alert, debug, task, bot and runtime-execution routes. Those are also rate-limited.
- Until the host sets `OWNER_EMAIL` (or `OWNER_ACTION_TOKEN`), every owner-only screen and route returns 401 by design.
- In-process JavaScript VM execution is disabled in production. A governed external sandbox executor must be integrated and independently tested before production code execution can be enabled. Buddy curriculum generation is explicitly reported as a draft; it does not update model weights or create checkpoints. Multi-step agent output is a model-generated proposal, not executed actions.
