# Verify the committed tree before every push

## Why this exists

A local check can accidentally pass because the working directory contains an uncommitted file. The pushed commit does not contain that file, so CI or deployment can fail with a missing-module or typecheck error.

DreamCo's pre-push gate checks the exact local commit being pushed in a detached Git worktree. It never typechecks the dirty primary checkout.

## Install once per clone

```bash
bash scripts/install-git-hooks.sh
```

This sets the repository-local `core.hooksPath` to `.githooks`. It does not change global Git configuration. Re-run it in each fresh clone or worktree where the hook is needed.

## What runs

For each non-deletion ref in a push, `.githooks/pre-push` passes the pushed local commit SHA to `scripts/verify-committed-tree.sh`. The script:

1. Resolves the repository root and validates that the pushed SHA is a commit.
2. Creates a detached temporary worktree at that exact SHA.
3. Symlinks the checkout's existing `node_modules` when available; it never copies dependencies or links source files.
4. Runs the repository typecheck command inside the isolated worktree.
5. Removes the temporary worktree and directory on success, failure, or interruption.

The default command is `npm run check`. On the current repository baseline, `package.json` maps this to `tsc`. If a deployment target uses a different authoritative gate, configure the exact command for that checkout:

```bash
DREAMCO_COMMITTED_TREE_CHECK='the exact deploy typecheck command' git push
```

Do not substitute a different build or typecheck merely because it is faster. For example, use `npx -y @typescript/native-preview --noEmit` only for a target whose actual deployment gate runs that exact command.

## Dependencies

Install dependencies before pushing:

```bash
npm ci
bash scripts/install-git-hooks.sh
```

If `node_modules` is absent, the check still runs in the isolated worktree and will fail normally if the selected command's dependencies are unavailable. The script does not run an install or access the network.

## CI and safety boundary

GitHub Actions already checks the commit checked out by the runner; this local hook closes the separate dirty-working-tree gap before a push. A local hook is opt-in per clone and can be bypassed with Git's `--no-verify`; it is not a substitute for required protected-branch checks. Keep production branch protection and required CI checks enabled, and review the actual deployment workflow before declaring a branch protected.

A passing result proves only that the configured command passed against the selected committed tree. It does not prove runtime integration, deployment success, model training, or production readiness.
