# Repository Scan Update Standard

Buddy should publish an evidence-backed update after every authorized repository scan.

`scan → findings → evidence → proposed improvements → approved changes → tests → benchmark → regression → update comment`

Status values: `found`, `proposed`, `changed`, `verified`, `blocked`, `unknown`.

No code change, test result, benchmark result, or bug reproduction is claimed without corresponding evidence.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/scan_repository_benchmark_artifacts.py](tools/scan_repository_benchmark_artifacts.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
