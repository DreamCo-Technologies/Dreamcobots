# Buddy local file inspection

DreamCyber's shared security runtime has a defensive, read-only file inspection
entry point. It operates offline on a specific directory selected by its owner or
an authorized operator. It does not scan online accounts, intercept traffic, run
sample binaries, upload evidence, isolate processes, quarantine, delete or edit
files. This is not an antivirus replacement or an endpoint-monitoring service.

## Run the local inspection

From the repository with Python 3.11+ on a supported POSIX host:

```sh
python -m buddy.security.local_file_inspection /path/to/authorized-folder --confirm-authorized
```

For known-bad hash checking, obtain a trusted manifest independently and check
its verified SHA-256 digest from the trusted publisher or administrator. The
manifest is an ordinary JSON file with exactly the following fields: version
(integer 1) and sha256 (array of unique, lowercase 64-character SHA-256 strings).
No malware signatures are bundled. Pass the explicit path and digest together:

```sh
python -m buddy.security.local_file_inspection /path/to/authorized-folder --confirm-authorized --manifest /path/to/trusted-manifest.json --manifest-sha256 VERIFIED_SHA256
```

The digest authenticates the selected bytes against the supplied pin, not the
publisher or freshness of the manifest. Do not derive the expected pin from an
untrusted download. No manifest means heuristic-only operation; zero matches
does not mean safe.

## Interpret the private JSON output

- `known_bad_hash_match`: SHA-256 equals an indicator in the explicitly trusted
  local manifest. Independent evidence is necessary to establish maliciousness.
- `suspicious`: simple executable/script header or double-extension indicator
  under a document-like name. Legitimate files may trigger these clues.
- `no_known_match`: neither local indicator nor filename/header heuristic matched.
  New, encrypted, archived, obfuscated and fileless threats can go unnoticed.
- `unscanned`: the input was excluded, unreadable, oversized, changed, timed out
  within a read loop, or outside supported traversal boundaries.
- `partial`: the scanner cannot establish complete coverage of the selected
  scope under the supplied limits. Unknown remaining entries are not counted as
  inspected. An empty scan or no detected indicator never certifies malware-free
  status.

Exit 0 means the scan ran to completion within its declared scope and no
indicator matched; exit 1 means at least one indicator matched with complete
scope coverage; exit 2 means refusal, incomplete coverage, or input error.
Inspect the count and coverage fields even on nonzero exits. The report contains
relative filenames, digests and findings, not file contents. These are private
local records; filename/hash metadata can itself be sensitive. Do not post output
to public issues, Actions logs, cloud storage, or model training datasets without
explicit review.

Defaults are 10,000 directory entries, 64 MiB per file, 512 MiB aggregate bytes,
20 nested levels and a 120-second cooperative processing budget. The bounds can
be lowered using `--max-entries`, `--max-file-bytes`, `--max-total-bytes`,
`--max-depth` and `--max-seconds`. The tool does not follow symbolic links,
scan multi-link files, traverse different-device mounts or read special files.
It checks file and directory identity around reads. These checks are not a
snapshot or isolation boundary: use a trusted offline filesystem, not hostile
kernel or concurrently writable network mounts. Same-device bind mounts may
not be identifiable portably. Blocking kernel/filesystem calls can exceed the
cooperative processing deadline. Unsupported platforms refuse rather than use
an unsafe fallback (Windows and iOS are not supported by this scanner).

## Test and future work

```sh
python -m unittest tests.test_buddy_security_local_file_inspection -v
```

The tests use inert synthetic fixtures for hash equality, heuristics, no-follow
traversal, authorization, budgets, partial output and CLI exit behavior. This
entry point is not proof of real endpoint access, AV accuracy, background
protection, managed-device policy compliance, an EDR integration or production
certification. Those require separate authorization, agent packaging, operating
system-specific connectors and independent evaluation.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/security/local_file_inspection.py](buddy/security/local_file_inspection.py)
- [server/buddy-local-chat-adapter.ts](server/buddy-local-chat-adapter.ts)
- [tools/buddy_local_bridge.py](tools/buddy_local_bridge.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/buddy-local-chat-adapter.test.ts](tests/buddy-local-chat-adapter.test.ts)
- [tests/test_buddy_local_bridge.py](tests/test_buddy_local_bridge.py)
- [tests/test_buddy_security_local_file_inspection.py](tests/test_buddy_security_local_file_inspection.py)
