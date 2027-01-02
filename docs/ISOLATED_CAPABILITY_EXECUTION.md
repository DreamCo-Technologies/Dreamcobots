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

The executor validates the candidate manifest and source/test counts, rejects symlinks, mounts the candidate read-only, disables networking, drops Linux capabilities, applies memory/CPU/PID limits, uses a read-only root filesystem and temporary no-exec storage, and enforces a timeout. It invokes only Python unittest discovery; no arbitrary command argument is accepted.

Execution evidence hashes the candidate and captured output. If BUDDY_SANDBOX_EVIDENCE_HMAC_KEY is configured, the receipt also receives an HMAC signature. Otherwise it is explicitly unsigned.

A passing isolated test run is not independent evaluation, mastery, production readiness or release authorization. Docker is a container boundary, not a substitute for a dedicated hardened VM when evaluating actively hostile code. The host kernel and Docker daemon remain part of the trust boundary.


## Audit another repository locally (no code execution)

After obtaining an authorized standalone clone yourself, inspect its committed tree with:

~~~bash
python tools/community_repository_audit.py /path/to/authorized-clone --authorized --query workflow > audit.json
~~~

Choose any local clone and repeat the command with another path to search different projects. The optional query matches relative component name, category or status; every item is still present in the receipt. This tool does not search or clone GitHub automatically, download dependencies, run hooks, invoke project scripts, execute tests, or modify the repository. It inspects exact local commit/tree objects, rejects linked/partial clones and external object stores, and stops on bounded metadata, file, byte and time limits. JSON/TOML/Python syntax and safe YAML structure are checked offline; missing PyYAML or unsupported YAML constructs are blocked. Other files are discovered but untested. The parser does not establish full workflow validity, security, or runtime function.

The receipt's SHA-256 binds the sorted compact JSON envelope (without the digest field). It is not a signature or independent proof. Worktree status reports observed staged or missing tracked-file changes, otherwise unknown; committed-tree results never imply an uncommitted checkout is clean. Review the local report before sharing it: relative names may be private. No source snippets or raw diagnostics are exported. Use a trusted Git/Python installation and do not modify the clone concurrently. Exit 1 indicates a static failure, 2 indicates no complete receipt; exit 0 does not imply all components ran or production readiness.

For real runtime checks, inspect the project's code and licenses first, obtain explicit permission and use a separately configured offline sandbox with no credentials, network, or repository write access. The existing constrained capability executor accepts compiler-generated candidates and is not a blanket arbitrary-project runner. This audit never authorizes repair, release, benchmark claims or training. Third-party source and reports require separate rights/consent before training or publishing.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [tools/community_repository_audit.py](../tools/community_repository_audit.py); focused test: [tests/test_community_repository_audit.py](../tests/test_community_repository_audit.py).
- Component: [tools/run_capability_sandbox.py](../tools/run_capability_sandbox.py); focused test: [tests/test_run_capability_sandbox.py](../tests/test_run_capability_sandbox.py).
