---
title: Plan for beginner-friendly pull request checks
category: contributing
summary: What a first-time contributor's pull request faces today, and the owner-approved steps that would make one fast check the only one they need to pass.
---

# Beginner-friendly pull request checks

Measured 2026-12-31 on `main` at `8ea94ac805`. Nothing in this plan has been switched on. Every
step that changes an existing workflow needs the owner's approval, and no workflow is deleted.

## What a pull request faces today

- The repository has **348 workflows**. **About 242 of them can start on a pull request.**
- Two recent pull requests each started **46 and 75 checks**. Each had **3 or 4 red checks**
  that had nothing to do with the change (see below).
- The checks used about **2 hours of runner time per pull request**. The longest,
  `supply-chain`, ran **50 to 60 minutes** and failed both times.
- A pull request that only adds a file under `contributions/` still starts **23 workflows**,
  including `supply-chain`.

| Red check seen on beginner-style pull requests | Workflow | Known cause (from CLAUDE.md) |
|---|---|---|
| supply-chain (50 to 60 min) | `release-supply-chain-evidence.yml` | 52 secret-scan findings awaiting owner review (#21091) |
| trusted-code | `code-trust-gate.yml` | Not yet explained |
| certify | `buddy-inhouse-capability-certification.yml` / `full-system-certification.yml` | Needs live services |
| Workers Builds: dreamcobots | Cloudflare app, not a workflow | Cloudflare error; owner to send the dashboard message |

A newcomer can't tell which of these they caused. That's the biggest reason people give up on a
first pull request.

## What this change adds (already in this branch)

- **Beginner PR check** (`.github/workflows/beginner-pr-check.yml`): one job, under 8 minutes,
  no secrets. It checks contributions with plain-word fixes, runs the checker's own tests, lints
  changed Python files and checks that changed YAML and JSON can be read.
- **Welcome workflow**: one friendly comment on a newcomer's first issue or pull request.
- Guides, forms and examples so a beginner never needs to read the rest of the repository.

## Steps that need the owner's approval

1. **Make "Beginner PR check" a required check** in branch protection for `main`.
2. **Skip the heavy workflows for contribution-only pull requests.** Add this to the
   `pull_request:` trigger of each workflow listed below. It changes nothing for code changes:

   ```yaml
   paths-ignore:
     - "contributions/**"
     - "**/*.md"
   ```

   Only add `**/*.md` where a workflow doesn't check documentation.

   Workflows that start on a contributions-only pull request today:
   `buddy-daily-audit`, `buddy-dreamco-learning`, `buddy-markdown-gap-audit`,
   `buddy-pr-read-only-triage`, `code-trust-gate`, `codeql`, `dependabot-auto-merge`,
   `deploy-buddy-pages`, `documentation-catalog`, `dreamco-global-reconciliation`,
   `dreamco-pr-review-guardian`, `dreamco-pr-review-issue-gate`, `dreamco-pr-sentinel`,
   `dreamco-production-readiness`, `dreamco-safe-formatter`, `five-minute-repository-health`,
   `hollywood-studio-ci`, `master-preflight-gate`, `media-studio-and-seo`, `pr-quality-gate`,
   `pr-review-manifest`, `python-vibe-re`, `release-supply-chain-evidence`.
   Keep `codeql` and the PR sentinel if the owner wants a security look at every pull request.
3. **Give `supply-chain` a path filter** (or run it on `main` and nightly only). At 50 to 60
   minutes it is the slowest check on every pull request, and it's red for a known reason.
4. **Set "Require approval for first-time contributors"** (Settings > Actions). This is
   GitHub's default and protects the repository's minutes from spam pull requests.
5. **Create the labels** in `.github/labels.yml` (Issues > Labels), and tag 10 to 20 small
   issues `good first issue`.
6. **Review the workflows that use `pull_request_target`**: the new welcome workflow does (it
   needs it to comment on forks, and it never runs the pull request's code). Check that no
   older workflow checks out pull request code under `pull_request_target`.

## How to tell it worked

A pull request that only adds a lesson should show one required check, green in under 5
minutes, plus a welcome comment. Track: time to first green check, share of first-time pull
requests that get merged, and how many newcomers come back for a second one.
