# Buddy Live Learning Bridge

`live_learning_bridge.py` is the boundary between Bootcamp's task-to-resource route and Buddy's existing execution/evidence systems.

- `prepare_learning_execution` emits a `dreamco.learning_execution_request.v1` packet.
- The normal Buddy runtime must enforce user approval, tool permissions, sandboxing, budgets, and audit logging before executing it.
- `evaluate_learning_completion` consumes a completion event and delegates promotion decisions to the continuous-learning controller.
- The bridge does not itself fetch third-party content, execute tools, invoke paid models, or train weights.

## Completion evidence required for promotion

A successful task is not enough. The bridge only permits capability promotion when the controller's full evidence gate passes:

- `run_id` identifies the actual execution.
- `commit_sha` identifies the exact 40-character repository commit.
- `baseline_ref`, `holdout_ref`, `regression_ref`, and `safety_ref` identify the corresponding independent evidence.
- `artifact_refs` and `provenance_refs` are non-empty lists of non-empty strings.
- The runtime reports `status=succeeded`, and success, verification, regression, safety, and holdout values are actual JSON booleans.
- External assistance is recorded but cannot be promoted as native mastery.

Missing provenance remains an explicit promotion blocker; it is not filled with inferred values. The completion bridge validates references and event shape, not the bytes behind remote artifact URLs.

## Model-weight claims

The bridge never certifies that model weights were trained. A `weights_trained=true` event is treated as an unverified claim and blocks promotion until a separate trusted checkpoint verifier validates the actual checkpoint and trainer evidence. A filename, URI, SHA-256 string, or caller-supplied Boolean is not proof that a valid model checkpoint exists.

## Runtime boundary

`buddy/fleet_runtime/executor.py` detects `input.learning_request` on a normal FleetExecutor task and calls this bridge after the existing task permission and input guardrail checks. A ready route is attached to the task and returned as `result.learning_execution`; workflow-engine tasks also receive the ordered Bootcamp learning steps in their workflow plan. Paid and account-gated sources stop at the existing `approval_required` result. A route with no eligible resource returns `learning_blocked`.

This is a live runtime integration point, but it is not proof of a complete external course or tool execution. The current FleetExecutor engines are deterministic planning/analysis/classification/drafting engines; the bridge does not fetch external course bodies or run arbitrary labs. Do not mark end-to-end learning completion until a real sandbox run, completion event, and evidence persistence test pass.

## Test discovery and local verification

Run the focused tests from the repository root with the same Python interpreter used by your editor:

```bash
python -m pytest --collect-only -q \
  buddy/learning/continuous_learning_controller_test.py \
  buddy/learning/registered_runner_test.py \
  buddy/learning/workflow_benchmark_readiness_test.py \
  buddy/bootcamp/live_learning_bridge_test.py

python -m unittest \
  buddy.learning.continuous_learning_controller_test \
  buddy.learning.registered_runner_test \
  buddy.learning.workflow_benchmark_readiness_test \
  buddy.bootcamp.live_learning_bridge_test
```

If VS Code reports a discovery error while the command works in a terminal:

1. Run **Python: Select Interpreter** and choose the exact environment where the repository dependencies and pytest are installed.
2. Run `python -m pytest --collect-only` in that interpreter first. Fix the first import or collection error before changing editor settings.
3. Check the VS Code Output panel's **Python** and **Python Test Log** channels for the actual pytest command and working directory.
4. Use the current `python.defaultInterpreterPath` setting for a workspace default; the old `python.pythonPath` setting in older Stack Overflow examples is deprecated.
5. Keep test collection arguments aligned with the repository root and the test paths being discovered.

The GitHub Actions learning runner performs the same focused pytest collection check before executing the unittest suite, so a broken import or test-discovery regression fails CI instead of silently disappearing from Test Explorer.


## Trusted evidence verification gate

The completion event's `verified` field is an assertion, not proof. `evaluate_learning_completion` therefore requires the host runtime to provide an `evidence_verifier` callback before it can mark an event verified for promotion. The callback must resolve and validate the immutable artifact and provenance references, exact commit, baseline, independent holdout, regression, and safety receipts against the trusted evidence store. If the callback is absent, raises, or returns anything other than literal `True`, the event may be retained for diagnosis but `promote=false`. The bridge does not itself verify checkpoint bytes; model-weight claims remain unverified until the separate checkpoint verifier and signed training-run workflow succeed.

This adapter still does not fetch external course bodies, execute arbitrary lab code, launch compute, or train weights. It prepares a request for the existing host-owned executor and validates the returned receipt. A passing Bootcamp study session can create learning evidence; it does not automatically authorize shared SFT ingestion or weight updates.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_branch_recovery_executor.py](tests/test_buddy_branch_recovery_executor.py)
- [tests/test_buddy_reasoning_local_executor.py](tests/test_buddy_reasoning_local_executor.py)
- [tests/test_division_benchmark_executor.py](tests/test_division_benchmark_executor.py)
