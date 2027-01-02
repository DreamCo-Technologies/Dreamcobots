# Scan Source Register

Every source must have a unique source ID, owner, scope, access mode, freshness requirement, retrieval timestamp, pagination status, source revision, and evidence digest.

| Source ID | Source | What it establishes | What it does not establish | Refresh rule |
|---|---|---|---|---|
| SRC-GIT-MAIN | Git tree and tracked files on main | Exact repository contents at SHA | Runtime behavior | Every scan |
| SRC-GIT-BRANCHES | Remote branch refs | Branch names and head SHAs | Safe mergeability | Every recovery scan |
| SRC-GIT-COMPARE | Git compare API | Ahead/behind, merge base, changed files | Semantic safety of merge | Every branch review |
| SRC-GITHUB-PR | Pull request API | PR state, head/base, diff, checks | Production readiness | Every PR review |
| SRC-GITHUB-ISSUE | Issue API | Reported work and disposition | Root cause unless verified | Daily, paginate fully |
| SRC-GITHUB-ACTIONS | Workflow runs/checks | Run conclusion for exact SHA | Feature-wide readiness | Every run and daily |
| SRC-TEST-REPORT | Test runner reports | Test outcomes in recorded environment | Untested integrations | Every test run |
| SRC-SECURITY | SAST, dependency, secret scanners | Findings within tool scope | Absence of all vulnerabilities | Every PR + scheduled |
| SRC-INTEGRATION | Provider/local probe receipts | Specific connection behavior | Other providers or environments | Per integration and release |
| SRC-TRAINING | Signed training/checkpoint/eval receipts | Actual training events and results | Other model targets | Per target/run |
| SRC-DEPLOYMENT | Deployment platform and smoke tests | Specific deployed revision | Other environments | Every deployment |
| SRC-OPS | Monitoring, backup, restore, incident systems | Operational evidence | Untested recovery paths | Scheduled exercises |
| SRC-DOCS | Requirements, ADRs, runbooks | Declared intent and contracts | Implementation | Every change |
| SRC-READINESS-LEDGER | `buddy-production-readiness-ledger` | Append-only run history, exact source SHA, artifact digests, coverage and completeness summaries | Passing tests or production readiness | Every successful manual mainline scan |

## Evidence provenance

For every external snapshot retain:
- source ID and canonical URL/API resource;
- fetched_at UTC;
- repository and commit SHA when applicable;
- pagination_complete and any truncation/permission errors;
- response digest (SHA-256);
- tool name/version and query scope;
- redacted evidence pointer.

Never store credentials, tokens, private personal data, raw mailbox contents, or secrets in the registry. Store secret names and presence/validation state only.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/dreamco_portfolio_source_scan.py](tools/dreamco_portfolio_source_scan.py)
- [tools/scan_open_source_ai_ecosystem.py](tools/scan_open_source_ai_ecosystem.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_dreamco_portfolio_source_scan.py](tests/test_dreamco_portfolio_source_scan.py)
