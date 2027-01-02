# Simple provider, secret and model onboarding

## Add a provider connection

The existing App Connections page is the guided entry point. It includes a unified access catalog, a Connect App plan, a Store a Secret dialog, authentication choices, and a local Keychain intake path.

1. Open `website/connections.html`.
2. Choose **Store a secret** for a provider key. The local Keychain intake requires the local bridge and explicit confirmation; the page clears the password field after submission.
3. Give the key a short reference name, such as `OPENAI_API_KEY`. Buddy should store and pass only this reference in connection metadata.
4. Choose **Connect app**, select the official provider, and save a scoped connection plan.
5. Check the connection audit. A configured credential reference is not a live provider connection; exact-model health probes are still required.

Do not paste passwords, API keys, recovery codes or MFA codes into Buddy chat, Markdown, issue comments, repository files, generated project ZIPs or browser localStorage. If the local Keychain bridge is unavailable, use the user's deployment secret manager and record only the reference name.

## Add or discover a model

The Model Benchmark Lab is the catalog and routing entry point at `website/models.html`. It already supports provider-diverse discovery, source/setup links, model selection, benchmark planning and user-defined model-size requirements.

For a new model, Buddy should collect only the minimum metadata needed to prepare a reviewable catalog change:

- provider and exact model ID;
- official model card/API documentation URL and revision/date checked;
- modality and capabilities;
- model/license and acceptable-use terms;
- context limits, supported input/output formats and region;
- local, hosted or open-weight deployment route;
- secret reference name (never the secret value);
- pricing or free-quota terms and an owner-approved per-run spend cap;
- data-classification ceiling, retention terms and training-use permission;
- adapter test, exact-model probe and benchmark evidence.

Buddy should prepare a catalog/adapter change and its tests. It must not accept provider terms, download gated weights, spend money, train on provider output or enable a live route without the relevant approval. A model is not "connected" because its name appears in the catalog or because a credential reference exists.

## Easy-by-default experience

- Show one provider card with **Connect**, **Store key**, **Test connection**, and **Choose model** actions.
- Reuse one provider account across its eligible models; do not ask the user to add the same key repeatedly.
- Validate the provider, model ID and official source before asking for a secret.
- Ask for the secret once in the secure host-side intake, then store only its reference.
- Test connectivity without exposing credentials; report configured, reachable, exact-model-verified and benchmark-verified as separate states.
- Explain errors in plain language and offer a safe next step.
- Make local models first-class and prefer them when quality, latency, privacy and hardware permit.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [website/connections.html](../website/connections.html); focused test: [tests/model-onboarding-ux.test.mjs](../tests/model-onboarding-ux.test.mjs).
- Component: [website/models.html](../website/models.html); focused test: [tests/model-onboarding-ux.test.mjs](../tests/model-onboarding-ux.test.mjs).
