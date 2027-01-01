# Privacy check for the public documentation library

Scanned 2212 documents and 36 library volumes that the public site would publish. `.agents/` and `.github/` working notes are never published.

- **Held back from the site:** 3 documents and 3 volumes.
- **Notes only (still published):** 19 documents mention local addresses or computer paths, which are normal in setup instructions.

Samples are shortened so this report does not repeat a secret.

## What was found

| Level | Kind | Matches |
|---|---|---|
| exclude | Email address | 2 |
| exclude | Marked private in a report | 3 |
| note | Local or private network address | 34 |
| note | Personal computer path | 18 |

## Held-back documents

| Document | Reasons | First lines |
|---|---|---|
| `reports/DATA_PACKAGE_LICENSE_QA_REVIEW.md` | Email address, Marked private in a report | 115 (`onet…rg`), 192 (`onet…rg`), 459 (`inte…ly`) |
| `reports/DATA_PACKAGE_PRODUCT_PLAN.md` | Marked private in a report | 70 (`inte…ly`) |
| `reports/MARKDOWN_IMPLEMENTATION_GAP_AUDIT.md` | Marked private in a report | 327 (`Do n…sh`) |

## Held-back volumes

A volume is held back when it bundles a held-back document or a working note.

| Volume | Held-back sources |
|---|---|
| `docs/library/agents-and-instructions/volume-01.md` | `.agents/memory/MEMORY.md`, `.agents/memory/ai-cost-optimization.md`, `.agents/memory/browser-cache-fix.md`, `.agents/memory/buddy-auth.md` and 27 more |
| `docs/library/reports-and-evidence/volume-02.md` | `reports/DATA_PACKAGE_LICENSE_QA_REVIEW.md`, `reports/DATA_PACKAGE_PRODUCT_PLAN.md` |
| `docs/library/reports-and-evidence/volume-03.md` | `reports/MARKDOWN_IMPLEMENTATION_GAP_AUDIT.md` |

## How to release a document

1. Open it and remove or replace the private detail (or confirm it is meant to be public).
2. Run `python3 tools/check_public_privacy.py` again. It drops the document from the list once it is clean.
3. To publish something the scanner still flags, a person adds it to `config/public-library-approvals.json` with `approved_by` and `reason`, then runs this tool again.
