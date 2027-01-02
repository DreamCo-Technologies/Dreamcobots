# Repository Implementation Quality Gate

The gate inventories tracked source files and detects high-confidence unfinished implementation signals, including NotImplementedError, explicit placeholder/stub markers, implementation TODOs, pass-only Python functions, empty files and Python syntax errors.

## Commands

Repository-wide inventory (report-only):

~~~bash
python tools/implementation_quality_gate.py --all --report artifacts/implementation-quality/repository.json
~~~

Fail a pull request when changed production source contains a high-severity finding:

~~~bash
python tools/implementation_quality_gate.py --changed-only --base-ref origin/main --fail-on-high
~~~

Reviewed exceptions belong in config/implementation-quality-allowlist.json. Every exception must be path-scoped and include a reason. Broad wildcards should not be used to silence entire subsystems.

Test fixtures and test-only placeholders are retained as informational findings rather than production blockers. The full-repository scan is an inventory, not a claim that every existing finding is newly introduced or already remediated. The changed-file gate prevents new high-confidence placeholder regressions while the backlog is triaged.

Static scanning is not proof of correctness or runtime readiness. It must be paired with focused tests, integration tests, sandbox execution, security review and independent evaluation.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [tools/implementation_quality_gate.py](../tools/implementation_quality_gate.py); focused test: [tests/test_implementation_quality_gate.py](../tests/test_implementation_quality_gate.py).
- Component: [tools/implementation_quality_gate.py](../tools/implementation_quality_gate.py); focused test: [tests/test_implementation_quality_gate_html_placeholders.py](../tests/test_implementation_quality_gate_html_placeholders.py).
