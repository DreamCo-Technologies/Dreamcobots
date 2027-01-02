# Buddy repository ingestion and source-cited retrieval

The internal repository index is a retrieval system, not a model-training dataset. It records exact file paths, line ranges, Git commit SHA, and content hashes so Buddy can cite the code and architecture it actually searched.

## Build
1. Use an isolated trusted checkout of `DreamCo-Technologies/Dreamcobots`.
2. Store an Ed25519 private signing key outside the repository (for example, in a protected worker secret file).
3. Run:
   `python tools/index_authorized_repository.py --repo-root . --approval-ticket "Explicit repository-owner approval recorded in this request" --signing-key /secure/path/index-signing-key.pem --out artifacts/buddy-repo-index`
4. Verify `index-manifest.sig` with the matching trusted public key before publishing the index artifact.
5. Search with:
   `python tools/query_repo_index.py --index artifacts/buddy-repo-index/buddy-repo-index.sqlite3 --query "training authorization manifest" --limit 8`

The allowlist indexes first-party config, docs, stages, tools, tests, website, workflow, and README material. It excludes dependency/vendor/build/artifact/private directories, binary files, oversized files, and files matching credential/private-key patterns. The output includes a signed manifest, SQLite FTS5 database, and JSONL chunks with pinned source citations.

## Important
- The policy records internal retrieval approval only. It does not grant AI training rights, commercial redistribution rights, or contributor rights.
- The indexer requires an approval ticket and an external Ed25519 signing key; never commit the private key.
- Buddy must quote/cite only retrieved excerpts and must say when the index is missing or stale.
- This PR adds the ingestion and query implementation. The actual index build, signature verification, artifact publication, and Buddy runtime integration must execute on the trusted repository worker before claiming ingestion is complete.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_local_repository.py](tools/buddy_local_repository.py)
- [tools/buddy_repo_learning.py](tools/buddy_repo_learning.py)
- [tools/buddy_source_bootcamp_planner.py](tools/buddy_source_bootcamp_planner.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_repo_learning.py](tests/test_buddy_repo_learning.py)
