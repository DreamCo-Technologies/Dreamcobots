#!/usr/bin/env bash
# Bootstrap, test, and publish the standalone DreamCo Media Studio package.
# Safe defaults: preserve existing files, never force-push, and create a private
# GitHub repository if it does not exist yet.
set -Eeuo pipefail

REMOTE="DreamCo-Technologies/dreamco-media-studio"
BRANCH="main"
SKIP_PUSH=0
CREATE_VISIBILITY="private"

usage() {
  cat <<'EOF'
Usage: bash scripts/init_and_push.sh [--skip-push] [--public]

From the media_studio/ directory, this script:
  1. Creates any missing package directories without overwriting files.
  2. Creates/uses a Python virtual environment.
  3. Installs CPU PyTorch, media dependencies, and this package.
  4. Runs the complete media_studio/tests suite.
  5. Initializes a standalone Git repository if needed.
  6. Creates DreamCo-Technologies/dreamco-media-studio if absent
     (private by default), then pushes main without force.

Options:
  --skip-push  Run setup/tests and prepare a local commit, but do not publish.
  --public     Create the GitHub repository as public if it does not exist.
  --help       Show this help.
EOF
}

while (($#)); do
  case "$1" in
    --skip-push) SKIP_PUSH=1 ;;
    --public) CREATE_VISIBILITY="public" ;;
    --help|-h) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

for dir in core engines training tests docs scripts .github/workflows; do
  mkdir -p "$dir"
done

if [[ ! -f pyproject.toml || ! -f .gitignore ]]; then
  echo "Expected pyproject.toml and .gitignore in $ROOT; refusing to fabricate package metadata." >&2
  exit 1
fi

PYTHON_BIN="${PYTHON_BIN:-python3}"
command -v "$PYTHON_BIN" >/dev/null 2>&1 || { echo "Python 3 is required." >&2; exit 1; }
"$PYTHON_BIN" -c 'import sys; assert sys.version_info >= (3,10), "Python 3.10+ required"'

if [[ ! -d .venv ]]; then
  "$PYTHON_BIN" -m venv .venv
fi
VENV_PY="$ROOT/.venv/bin/python"
PIP=("$VENV_PY" -m pip)

"${PIP[@]}" install --upgrade pip
# Keep torch/torchaudio/torchvision on the same CPU wheel index to avoid
# binary ABI and torchvision operator-registration mismatches in CI/local use.
"${PIP[@]}" install --index-url https://download.pytorch.org/whl/cpu torch torchaudio torchvision
"${PIP[@]}" install av soundfile pytest
"${PIP[@]}" install --editable . --no-deps

echo "Running Media Studio tests..."
"$VENV_PY" -m pytest tests -q

if [[ ! -d .git ]]; then
  git init --initial-branch="$BRANCH"
fi
if ! git rev-parse --verify HEAD >/dev/null 2>&1; then
  git add -A
  if git diff --cached --quiet; then
    echo "No files to commit; refusing to create an empty repository." >&2
    exit 1
  fi
  git -c user.name="${GIT_AUTHOR_NAME:-DreamCo Bootstrap}" \
      -c user.email="${GIT_AUTHOR_EMAIL:-dreamco-bootstrap@users.noreply.github.com}" \
      commit -m "chore(media): initialize DreamCo Media Studio"
else
  if [[ -n "$(git status --porcelain)" ]]; then
    git add -A
    git -c user.name="${GIT_AUTHOR_NAME:-DreamCo Bootstrap}" \
        -c user.email="${GIT_AUTHOR_EMAIL:-dreamco-bootstrap@users.noreply.github.com}" \
        commit -m "chore(media): bootstrap and verify standalone package"
  else
    echo "Working tree is clean; no commit needed."
  fi
fi

if (( SKIP_PUSH )); then
  echo "Local setup and tests passed. --skip-push requested; no remote changes made."
  exit 0
fi

command -v gh >/dev/null 2>&1 || { echo "GitHub CLI (gh) is required to create/check the remote repository." >&2; exit 1; }
gh auth status >/dev/null

if gh repo view "$REMOTE" >/dev/null 2>&1; then
  echo "Using existing GitHub repository: $REMOTE"
else
  echo "Creating $REMOTE as a $CREATE_VISIBILITY repository..."
  if [[ "$CREATE_VISIBILITY" == "public" ]]; then
    gh repo create "$REMOTE" --public
  else
    gh repo create "$REMOTE" --private
  fi
fi

if git remote get-url origin >/dev/null 2>&1; then
  CURRENT_REMOTE="$(git remote get-url origin)"
  case "$CURRENT_REMOTE" in
    *"$REMOTE".git|*"$REMOTE") ;;
    *) echo "origin points to '$CURRENT_REMOTE', not $REMOTE; refusing to replace it." >&2; exit 1 ;;
  esac
else
  git remote add origin "https://github.com/$REMOTE.git"
fi

git branch -M "$BRANCH"
# Deliberately no --force: non-fast-forward or existing unrelated history
# stops the script without overwriting remote work.
git push --set-upstream origin "$BRANCH"
echo "Published and pushed: https://github.com/$REMOTE"
