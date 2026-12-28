# Runtime connection evidence: owner setup

This program does not certify a connection by creating JSON or by testing mock data. The owner must run the probe on the actual authorized Buddy deployment. There are three declared connections: GitHub, a paired user-owned device, and a documented custom app/API. All must have valid production receipts before the Full System Certification may assert connected. Sandbox signatures cannot qualify a production connection. No production probes run automatically in CI.

## Before running

1. Choose the existing custom app and its documented, exact HTTPS GET health or metadata endpoint. It must return a configured JSON success field and deny an unauthenticated request (HTTP 401 or 403). The owner supplies a narrow, read-only token through the deployed host's private environment as `BUDDY_CUSTOM_APP_READ_TOKEN`; never send it in chat or commit it.
2. Sign in or authorize Buddy's own runtime GitHub integration with read-only access. The actual Buddy host receives its approved `GITHUB_TOKEN`. The probe verifies the configured account through authenticated `/user`, then the fixed DreamCo-Technologies/Dreamcobots repository metadata endpoint. A Dot/assistant connector, unauthenticated public request or an owner browser sign-in elsewhere is not proof that Buddy is connected.
3. Pair the actual user-owned device. Enroll its Ed25519 **public** key in the runtime's private host configuration, and securely retain the device key on the device. Configure a trusted HTTPS endpoint (an authorized existing relay can front the device). The endpoint must deny unauthenticated calls and return a signature over Buddy's fresh short-lived challenge. A POSIX laptop or server can run the optional owner-operated `python3 tools/runtime_device_probe_server.py --config /path/to/private-device-config.json`; it requires the device key, owner-controlled TLS certificate/key and `BUDDY_DEVICE_PROBE_TOKEN`. The responder listens on loopback by default, never performs commands, never logs requests, and is not automatically exposed or installed on phones/consoles. Use an already-authorized secure connection/relay rather than opening an unsolicited public port. Do not claim a phone or console is paired without a real compatible responder.
4. On the actual Buddy host, generate a dedicated Ed25519 runtime evidence signing key through the owner's secure host key management. Store the private key outside Git with owner-only permissions (0600). Review and commit **only** the public key in `config/runtime-probe-trusted-signers.json` before testing. The registry starts empty. Register a distinct signer ID, `approved: true`, raw Ed25519 public bytes base64 as `public_key_ed25519`, allowed `connection_ids` and `environments`. Keep sandbox-only signers scoped to `sandbox`. Enrollment is a separate owner-reviewed change, not a receipt. Never generate or commit the owner's private key through CI.
5. Use an exact deployed Git checkout. Its `git rev-parse HEAD` must match both the owner-reviewed host config `commit_sha` and trusted deployment variable `BUDDY_DEPLOYED_COMMIT_SHA`; set `BUDDY_DEPLOYED_ENVIRONMENT` from the actual deployment, not a desired result. The host must actually be running the reviewed Buddy revision. Do not label a sandbox as production to clear a gate.

## Private host configuration

All files/values are owner-managed outside the repository. These names describe fields; examples below are field names or placeholders, not credentials. On a POSIX host, the `--config` file and private keys must be regular owner-owned files with mode 0600. No token values in the JSON.

- `schema`: `dreamco.runtime_probe_host_config.v1`
- `owner_approved`: true only following review of the listed endpoints and credentials.
- `approved_connections`: selected IDs among `github`, `custom_app`, `local_device`.
- `commit_sha`, `environment` (`sandbox` or `production`), `signer_id`, `signing_key_file` (outside Git).
- `github_login`: expected GitHub account authorized by owner.
- `custom_app_endpoint`: exact documented HTTPS GET path with no query/userinfo/fragment; `custom_app_expected_field` and `custom_app_expected_value` describe the safe documented success indicator.
- `device_endpoint`: exact HTTPS `/runtime-probe` endpoint on approved device/relay; `device_public_key_ed25519`: paired device raw Ed25519 public key in base64; token supplied as `BUDDY_DEVICE_PROBE_TOKEN` in runtime and responder host environment.

Device responder config schema is `dreamco.runtime_device_probe_host.v1`, `owner_approved`, `environment`, `device_key_file`, `tls_cert_file`, `tls_key_file`, optional `bind_host` (default `127.0.0.1`), `port` (default 9443). TLS/private-key files stay outside Git. The device owner must manually approve startup. Challenge query is one-time, expires in 60 seconds, is bound to the tested Buddy revision/environment, and is signed only after token authentication. A repeated nonce is rejected during its validity window. The probe itself also verifies the exact outstanding challenge and signature, so replay of a response to another challenge fails.

## Run and review

On the actual authorized POSIX Buddy checkout, install the project's approved cryptography dependency (`requirements-tools.txt`). For each approved connection:

```sh
python3 tools/write_runtime_connection_probe.py --connection github --config /path/to/private-runtime-probe-config.json
python3 tools/write_runtime_connection_probe.py --connection local_device --config /path/to/private-runtime-probe-config.json
python3 tools/write_runtime_connection_probe.py --connection custom_app --config /path/to/private-runtime-probe-config.json
```

Only an interactive owner confirmation permits a bounded GET. Public DNS addresses are screened and pinned for TLS, redirects are rejected, and no credentials/response body go to the evidence. The writer proposes a signed receipt under `artifacts/telemetry/runtime-probes/` and updates `config/runtime-connection-evidence.json` locally; it never commits, pushes, sends email, spends, or deploys. Review the claims, then commit the exact receipt and evidence entry on an existing review branch. Verify `python3 tools/audit_runtime_connections.py` on that committed tree. The audit rejects unsigned, tampered, expired, uncommitted, untrusted-environment, unapproved/unknown signer, wrong source, duplicate active, or post-test source-changed evidence. Only reviewed evidence files and deterministic evidence projections may follow a tested source revision. Retest after a runtime or connection-policy change; proofs expire after at most seven days. A sandbox result remains sandbox-only. A failed probe leaves the connection unverified; no manual status edits or credential disclosure resolve it.
