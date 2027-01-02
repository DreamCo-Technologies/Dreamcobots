# Buddy Permissioned Research & Open-Source Knowledge Vault

## Google Custom Search

The Google adapter uses the Custom Search JSON API endpoint over HTTPS and reads GOOGLE_SEARCH_API_KEY and GOOGLE_SEARCH_CX from the environment. A search cannot run without a signed, unexpired HMAC-scoped permit. The permit restricts topic terms, approved result domains, expiry, and query count. Result URLs are filtered using exact hostname or subdomain matching; HTTP and lookalike domains are rejected.

The interactive CLI requires the user to type APPROVE for the specific target. It records a local receipt and result metadata. It does not download or execute code, start training, or build a model wrapper. Raw snippets are reference-only and are never marked as eligible for proprietary training.

Use a high-entropy BUDDY_WEB_RESEARCH_HMAC_KEY (at least 32 characters) and protect it as a secret. Google credentials remain in GOOGLE_SEARCH_API_KEY and GOOGLE_SEARCH_CX. Never commit secrets or include them in logs.

## Open-source metadata vault

The harvester indexes metadata supplied by a source-specific discovery/review process. It does not crawl or execute repository content. Every entry records source URL, license evidence URL, SPDX identifier, attribution, version/commit, capabilities, retrieval time, and a metadata digest.

Unknown or proprietary licenses fail closed. Copyleft/share-alike sources are reference-only. CC-BY requires attribution and manual review. MIT, Apache, BSD, ISC, Unlicense, and CC0 are reuse candidates—not automatic training permission.

Training eligibility remains false unless a supported license candidate also has reviewer-verified license evidence, a passed rights review, and explicit training consent. This is an operational gate, not a legal opinion or guarantee of ownership.

## Research and ingestion boundaries

- Discovery, metadata indexing, reading, summarization, code reuse, and training eligibility are separate capabilities.
- No raw source code or dataset payload is stored by this metadata vault.
- No discovered code is executed by the harvester.
- Search result snippets and unreviewed metadata are not proprietary training data.
- Source-specific provider integrations must verify upstream license files, model cards, dataset cards, and version-pinned terms before marking evidence reviewed.
- Never infer a license from a repository host, popularity, README badge, or absence of a license file.

## Verification

Tests cover signed permit expiry and tampering, query and domain scope, the Google endpoint and result filtering, unknown/copy-left/attribution license handling, explicit rights and consent gates, atomic metadata persistence, and named persona/avatar/speech behavior.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/learning/buddy_knowledge_router.py](buddy/learning/buddy_knowledge_router.py)
- [tools/buddy_knowledge_synthesis.py](tools/buddy_knowledge_synthesis.py)
- [tools/buddy_library_knowledge.py](tools/buddy_library_knowledge.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_knowledge_router.py](tests/test_buddy_knowledge_router.py)
- [tests/test_buddy_knowledge_synthesis.py](tests/test_buddy_knowledge_synthesis.py)
- [tests/test_buddy_library_knowledge_router.py](tests/test_buddy_library_knowledge_router.py)
