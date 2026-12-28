#!/usr/bin/env bash
set -euo pipefail
REPO="$(git rev-parse --show-toplevel)"
git -C "$REPO" config --local core.hooksPath .githooks
echo "Installed repository-local hooks path: .githooks"
echo "The pre-push committed-tree gate will run for future pushes from this checkout."
