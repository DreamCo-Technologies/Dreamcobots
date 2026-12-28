#!/usr/bin/env bash
# Bootstrap, test, and publish the standalone DreamCo Media Studio package.
# Refuses dirty worktrees, unsafe staged files, unrelated remotes, and force pushes.
set -Eeuo pipefail

ORG_NAME="DreamCo-Technologies"
REPO_NAME="dreamco-media-studio"
BRANCH_NAME="main"
SKIP_PUSH=0
VISIBILITY="private"

usage() {
  cat <<'EOF'
Usage: bash scripts/init_and_push.sh [ORG_NAME] [REPO_NAME] [BRANCH_NAME] [--skip-push] [--public] [--help]
Run from the root of the standalone Media Studio package.
--skip-push  Install and test locally without creating/pushing a GitHub repository.
--public     Create the standalone repository as public (private is the default).
Positional arguments default to DreamCo-Technologies, dreamco-media-studio, and main.
EOF
}
POSITIONAL_INDEX=0
while (($#)); do
  case "$1" in
    --skip-push) SKIP_PUSH=1 ;;
    --public) VISIBILITY="public" ;;
    --help|-h) usage; exit 0 ;;
    -* ) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
    *)
      case "$POSITIONAL_INDEX" in
        0) ORG_NAME="$1" ;;
        1) REPO_NAME="$1" ;;
        2) BRANCH_NAME="$1" ;;
        *) echo "Too many positional arguments." >&2; usage >&2; exit 2 ;;
      esac
      POSITIONAL_INDEX=$((POSITIONAL_INDEX + 1))
      ;;
  esac
  shift
done

[[ "$ORG_NAME" =~ ^[A-Za-z0-9-]+$ ]] || { echo "Invalid GitHub organization name." >&2; exit 2; }
[[ "$REPO_NAME" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Invalid GitHub repository name." >&2; exit 2; }
[[ "$BRANCH_NAME" =~ ^[A-Za-z0-9._/-]+$ && "$BRANCH_NAME" != *".."* ]] || { echo "Invalid Git branch name." >&2; exit 2; }

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "=== [1/5] Checking source and working-tree safety ==="
REQUIRED_FILES=(
  "pyproject.toml" ".gitignore" "README.md" ".dreamco/capability.json" ".github/workflows/ci.yml"
  "core/consent_vault.py" "core/checkpoint_loader.py" "core/model_runtime.py" "core/media_assembler.py"
  "engines/identity_encoder.py" "engines/image_diffusion.py" "engines/video_generator.py"
  "engines/lip_sync.py" "engines/music_composer.py"
  "training/prepare_datasets.py" "training/train_stage1.py" "training/train_visual_music.py"
)
for file in "${REQUIRED_FILES[@]}"; do
  [[ -f "$file" ]] || { echo "Missing required source file: $file" >&2; exit 1; }
done
if [[ -d .git ]]; then
  [[ -n "$(git status --porcelain)" ]] && { echo "Working tree is not clean; commit or stash existing changes before running." >&2; exit 1; }
elif git -C "$ROOT" rev-parse --show-toplevel >/dev/null 2>&1; then
  PARENT_ROOT="$(git -C "$ROOT" rev-parse --show-toplevel)"
  PARENT_PREFIX="$(git -C "$ROOT" rev-parse --show-prefix)"
  if [[ -n "$PARENT_PREFIX" ]] && [[ -n "$(git -C "$PARENT_ROOT" status --porcelain -- "$PARENT_PREFIX")" ]]; then
    echo "The package has uncommitted changes in its parent repository; commit or stash them before publishing." >&2
    exit 1
  fi
fi

echo "=== [2/5] Creating non-destructive package/media folders ==="
mkdir -p core engines training tests scripts docs .dreamco .github/workflows \
  raw_media/voice raw_media/music raw_media/videos
for package in core engines training tests; do
  [[ -f "$package/__init__.py" ]] || : > "$package/__init__.py"
done
for media_dir in raw_media raw_media/voice raw_media/music raw_media/videos; do
  [[ -f "$media_dir/.gitkeep" ]] || printf '%s\n' "# Local media is ignored; use only authorized sources." > "$media_dir/.gitkeep"
done

echo "=== [3/5] Installing dependencies and running the complete test suite ==="
PYTHON_BIN="${PYTHON_BIN:-python3}"
command -v "$PYTHON_BIN" >/dev/null 2>&1 || { echo "Python 3 is required." >&2; exit 1; }
"$PYTHON_BIN" -c 'import sys; assert sys.version_info >= (3,10), "Python 3.10+ required"'
[[ -d .venv ]] || "$PYTHON_BIN" -m venv .venv
VENV_PY="$ROOT/.venv/bin/python"
[[ -x "$VENV_PY" ]] || { echo "Virtual environment Python is missing: $VENV_PY" >&2; exit 1; }
"$VENV_PY" -m pip install --upgrade pip
"$VENV_PY" -m pip install --index-url https://download.pytorch.org/whl/cpu torch torchaudio torchvision
"$VENV_PY" -m pip install --editable ".[media]" pytest
"$VENV_PY" -m pytest tests -q

echo "=== [4/5] Preparing a safe Git commit ==="
if [[ ! -d .git ]]; then
  git init --initial-branch="$BRANCH_NAME"
fi
CURRENT_BRANCH="$(git branch --show-current)"
if [[ "$CURRENT_BRANCH" != "$BRANCH_NAME" ]]; then
  if git show-ref --verify --quiet "refs/heads/$BRANCH_NAME"; then
    git switch "$BRANCH_NAME"
  else
    git switch -c "$BRANCH_NAME"
  fi
fi
git add -A
STAGED=()
while IFS= read -r path; do
  [[ -n "$path" ]] && STAGED+=("$path")
done < <(git diff --cached --name-only)
UNSAFE=()
for path in "${STAGED[@]}"; do
  case "$path" in
    raw_media/*)
      [[ "${path##*/}" == ".gitkeep" ]] || UNSAFE+=("$path") ;;
    .env|.env.*|.envrc|*/.env|*/.env.*|*/.envrc|.npmrc|*/.npmrc|.pypirc|*/.pypirc|.netrc|*/.netrc|.pgpass|*/.pgpass|.my.cnf|*/.my.cnf|.vault-token|*/.vault-token|.docker/*|*/.docker/*|.kube/*|*/.kube/*|.aws/*|*/.aws/*|.ssh/*|*/.ssh/*|.azure/*|*/.azure/*|.gcloud/*|*/.gcloud/*|.terraform/*|*/.terraform/*|*id_rsa*|*id_ecdsa*|*id_ed25519*|*.pem|*.p8|*.p12|*.pfx|*.key|*.crt|*.cer|*.der|*.jks|*.keystore|*.kdbx|*credentials*|*secret*|*/checkpoints/*|*/vault/*|*/embeddings/*|*.sqlite|*.sqlite3|*.db|*.pt|*.pth|*.ckpt|*.safetensors)
      UNSAFE+=("$path") ;;
  esac
done
if (("${#UNSAFE[@]}" > 0)); then
  git reset
  printf 'Unsafe local/secret files were unstaged; refusing to commit:\n' >&2
  printf '  %s\n' "${UNSAFE[@]}" >&2
  exit 1
fi
if (("${#STAGED[@]}" > 0)); then
  git -c user.name="${GIT_AUTHOR_NAME:-DreamCo Bootstrap}" \
      -c user.email="${GIT_AUTHOR_EMAIL:-dreamco-bootstrap@users.noreply.github.com}" \
      commit -m "chore(media): bootstrap standalone Media Studio package"
fi

if (( SKIP_PUSH )); then
  echo "Setup and tests completed. No remote changes requested."
  exit 0
fi

echo "=== [5/5] Publishing to GitHub without force-push ==="
command -v gh >/dev/null 2>&1 || { echo "GitHub CLI (gh) is required." >&2; exit 1; }
gh auth status
REMOTE="$ORG_NAME/$REPO_NAME"
if ! gh repo view "$REMOTE" >/dev/null 2>&1; then
  if [[ "$VISIBILITY" == "public" ]]; then
    gh repo create "$REMOTE" --public
  else
    gh repo create "$REMOTE" --private
  fi
fi
ACTUAL_VISIBILITY="$(gh repo view "$REMOTE" --json visibility --jq '.visibility')"
EXPECTED_VISIBILITY="$(printf '%s' "$VISIBILITY" | tr '[:lower:]' '[:upper:]')"
[[ "$ACTUAL_VISIBILITY" == "$EXPECTED_VISIBILITY" ]] || {
  echo "Repository visibility is $ACTUAL_VISIBILITY, expected $EXPECTED_VISIBILITY; refusing to change it automatically." >&2
  exit 1
}

EXPECTED_HTTPS="https://github.com/$REMOTE.git"
EXPECTED_SSH="git@github.com:$REMOTE.git"
if git remote get-url origin >/dev/null 2>&1; then
  ORIGIN="$(git remote get-url origin)"
  [[ "$ORIGIN" == "$EXPECTED_HTTPS" || "$ORIGIN" == "$EXPECTED_SSH" ]] || {
    echo "origin points to '$ORIGIN', not $REMOTE; refusing to replace it." >&2
    exit 1
  }
else
  git remote add origin "$EXPECTED_HTTPS"
fi

git push --set-upstream origin "$BRANCH_NAME"
echo "Published: https://github.com/$REMOTE"
