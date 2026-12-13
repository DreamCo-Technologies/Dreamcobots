#!/usr/bin/env bash
set -euo pipefail

export PYTHONPATH="\${PYTHONPATH:-.}"
ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

echo "== 1. Offline evidence unit tests =="
python -m pytest -v \
  tests/test_four_domain_evidence_gate.py \
  tests/test_evidence_emitter.py

echo "== 2. Require production signing configuration =="
if [[ -z "\${BUDDY_EVIDENCE_SIGNING_KEY:-}" || \${#BUDDY_EVIDENCE_SIGNING_KEY} -lt 32 ]]; then
  echo "BLOCKED: set BUDDY_EVIDENCE_SIGNING_KEY (32+ bytes) in your local secret manager." >&2
  exit 2
fi

echo "== 3. Verify authentic evidence for the exact checked-out commit =="
COMMIT_SHA="$(git rev-parse HEAD)"
python scripts/collect_domain_evidence.py \
  --domain all \
  --artifacts-dir evidence/artifacts \
  --ledger-dir evidence/ledger \
  --commit-sha "$COMMIT_SHA" \
  --verify

echo "PASS: all four evidence domains verified for $COMMIT_SHA"
