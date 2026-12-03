# Isolated Capability Candidate Execution

The executor runs a compiler-generated candidate bundle in Docker only after the operator supplies an approval reference and a digest-pinned sandbox image.

Example:

~~~bash
python tools/run_capability_sandbox.py \
  --candidate build/capability-candidates/dreamdata.csv.normalizer \
  --image ghcr.io/dreamco/python-sandbox@sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST \
  --approval-reference DCO-APPROVAL-RECORD \
  --evidence artifacts/capability-runs/dreamdata.csv.normalizer.json
~~~

The placeholder image digest above is instructional only and is not a usable image reference.

The executor validates the candidate manifest, source/test counts, file types and size limits; rejects symlinks and unexpected top-level files; mounts the candidate read-only; disables networking; drops Linux capabilities; runs as an unprivileged UID; applies memory/CPU/PID limits; uses a read-only root filesystem and temporary no-exec storage; and enforces a timeout. It invokes only pytest against the candidate tests; no arbitrary command argument is accepted. The pinned local sandbox image must contain pytest. The executor uses `--pull=never`, so it will not download the image.

Execution evidence hashes the candidate and captured output. If BUDDY_SANDBOX_EVIDENCE_HMAC_KEY is configured, the receipt also receives an HMAC signature. Otherwise it is explicitly unsigned.

A passing isolated test run is not independent evaluation, mastery, production readiness or release authorization. Docker is a container boundary, not a substitute for a dedicated hardened VM when evaluating actively hostile code. The host kernel and Docker daemon remain part of the trust boundary.
