# Specialist repository access for Buddy validation

Dreamcobots keeps specialist discovery read-only. The central CI workflow always validates the local catalog and its contract tests.

## Optional live verification

To let GitHub Actions fetch the actual `dreamco-repo.json` and contracts/buddy-integration.json (planned — not in the repository yet) files from all 14 specialist repositories, configure an organization-approved, fine-grained read-only token as the Actions secret:

- Secret name: `DREAMCO_SPECIALIST_READ_TOKEN`
- Resource owner: `DreamCo-Technologies`
- Repository access: all 14 specialist repositories (or a dedicated read-only team/repository set covering them)
- Repository permission: `Contents: Read-only`
- No Issues, Actions, Administration, Deployments, or write permissions are needed.

Add the secret to Dreamcobots under **Settings → Secrets and variables → Actions**. Never place the token in source code, a manifest, a workflow literal, or a commit.

When this secret is present, `.github/workflows/specialist-repository-contract.yml` additionally fetches and validates each live manifest and integration contract. Without it, live verification is skipped; local schema and safety tests still run. A GitHub Actions `GITHUB_TOKEN` for Dreamcobots alone is not assumed to grant access to private sibling repositories.

## Readiness truth

A successful local catalog test is not proof that a specialist's domain implementation is complete. All 14 remain `review_pending` until domain tests, integration execution, security checks, immutable release evidence, and human review are complete.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_local_repository.py](tools/buddy_local_repository.py)
- [tools/validate_buddy_division_specialist_courses.py](tools/validate_buddy_division_specialist_courses.py)
- [buddy_os/assets/specialist_repository_registry.py](buddy_os/assets/specialist_repository_registry.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_specialist_repository_registry.py](tests/test_specialist_repository_registry.py)
