# GitHub Actions Live Health

GitHub-reported workflows: **100**
Requested target workflows: **16**
Target workflow records found: **11**
Target files missing on review branch: **7**
Active GitHub workflows without a local workflow file: **29**
Workflows with failures in the last 30 days: **9**

## Target workflows
- **Actions Failure Sweep** — state=active — local=True — latest=success — recent failures=0
- **Actions Failure Watch** — state=active — local=True — latest=skipped — recent failures=0
- **Actions Health** — state=active — local=True — latest=success — recent failures=0
- **All Bot Sandbox Campaign** — state=active — local=False — latest=success — recent failures=0
- **Buddy Actions Test Lab** — state=active — local=True — latest=success — recent failures=0
- **Builder Issue Reconciler** — state=active — local=True — latest=skipped — recent failures=0
- **CI Automation Workflows** — state=active — local=False — latest=failure — recent failures=0
- **CI** — state=active — local=False — latest=failure — recent failures=0
- **Code Trust Gate** — state=active — local=True — latest=success — recent failures=0
- **Deploy Buddy Website** — state=active — local=True — latest=success — recent failures=3
- **DreamCo Build** — state=active — local=False — latest=success — recent failures=0

## Target files missing from review branch
- `all-bot-sandbox-campaign.yml`
- `ci-automation.yml`
- `ci.yml`
- `dreamco-build.yml`
- `dreamco.yml`
- `dreamcobots_workflows.yml`
- `observability.yml`

## Active GitHub workflows with no local file
- .github/workflows/all-bot-sandbox-campaign.yml (planned — not in the repository yet)
- .github/workflows/auto-merge-intake.yml (planned — not in the repository yet)
- .github/workflows/benchmark-mastery-distillation.yml (planned — not in the repository yet)
- `.github/workflows/buddy-bootcamp-resource-categories.yml`
- `.github/workflows/buddy-custom-training-rewards.yml`
- .github/workflows/buddy-daily-capability-gap-lab.yml (planned — not in the repository yet)
- .github/workflows/buddy-evidence-acquisition-tests.yml (planned — not in the repository yet)
- .github/workflows/buddy-failure-learning.yml (planned — not in the repository yet)
- `.github/workflows/buddy-inhouse-capability-certification.yml`
- .github/workflows/buddy-learning-runtime-integration.yml (planned — not in the repository yet)
- .github/workflows/buddy-navigation-bootcamp.yml (planned — not in the repository yet)
- .github/workflows/buddy-preventive-site-audit.yml (planned — not in the repository yet)
- .github/workflows/buddy-production-evidence-preflight.yml (planned — not in the repository yet)
- `.github/workflows/buddy-provider-learning-libraries.yml`
- .github/workflows/buddy-recovery-systems.yml (planned — not in the repository yet)
- .github/workflows/buddy-safe-repair.yml (planned — not in the repository yet)
- .github/workflows/buddy-self-build.yml (planned — not in the repository yet)
- `.github/workflows/buddy-task-store-tests.yml`
- `.github/workflows/buddy-teacher-coverage-audit.yml`
- `.github/workflows/buddy-training-methods-hub.yml`
- `.github/workflows/buddy-training-taxonomy.yml`
- .github/workflows/ci-automation.yml (planned — not in the repository yet)
- `media_studio/.github/workflows/ci.yml`
- `.github/workflows/codex-scan-only.yml`
- .github/workflows/compatibility-repair-apply.yml (planned — not in the repository yet)
- .github/workflows/consolidated-evidence.yml (planned — not in the repository yet)
- .github/workflows/dependency-security-repair.yml (planned — not in the repository yet)
- .github/workflows/dreamco-build.yml (planned — not in the repository yet)
- .github/workflows/dreamco-five-minute-status-monitor.yml (planned — not in the repository yet)

## Evidence boundary
Live run state proves observed GitHub execution status only. It does not prove application correctness, benchmark mastery, or production readiness.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/audit_actions_health.py](tools/audit_actions_health.py)
- [tools/audit_actions_live.py](tools/audit_actions_live.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_benchmark_runner_main_postcss_vite_audit_actions_health_optional.py](tests/test_buddy_benchmark_runner_main_postcss_vite_audit_actions_health_optional.py)
