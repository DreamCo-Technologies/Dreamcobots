#!/usr/bin/env bash
set -euo pipefail

REPO="$(git rev-parse --show-toplevel)"
COMMIT="${1:-HEAD}"
CHECK_COMMAND="${DREAMCO_COMMITTED_TREE_CHECK:-npm run check}"
TMP_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/dreamco-committed-tree.XXXXXX")"
WORKTREE="$TMP_ROOT/worktree"

cleanup() {
  git -C "$REPO" worktree remove --force "$WORKTREE" >/dev/null 2>&1 || true
  rm -rf "$TMP_ROOT"
}
trap cleanup EXIT INT TERM

git -C "$REPO" cat-file -e "${COMMIT}^{commit}" 2>/dev/null || {
  echo "ERROR: '$COMMIT' is not an available commit in this repository." >&2
  exit 2
}

git -C "$REPO" worktree add --quiet --detach "$WORKTREE" "$COMMIT"

# Reuse installed dependencies without copying or exposing uncommitted source files.
if [[ -d "$REPO/node_modules" ]]; then
  ln -s "$REPO/node_modules" "$WORKTREE/node_modules"
fi

echo "Verifying committed tree: $(git -C "$REPO" rev-parse --short "$COMMIT")"
echo "Command: $CHECK_COMMAND"
(
  cd "$WORKTREE"
  bash -c "$CHECK_COMMAND"
)
echo "PASS: committed tree verified at $(git -C "$REPO" rev-parse --short "$COMMIT")"
