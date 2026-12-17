# Buddy global model cost and token optimization

**Status:** Implemented policy primitives with focused tests; production integration remains evidence-gated.

## Operating objective

Minimize measured cost per accepted task and tokens per accepted task across every model target and agent. Cost is optimized only after capability, quality, reliability, context, privacy, rights, adapter-readiness, and approval constraints pass. A free but incorrect model is not a cost saving.

## Shared policy primitives

- `server/buddy-cost-optimizer.ts` estimates token budgets, calculates request cost from separate input/output rates, and ranks candidates by measured price only after all gates pass.
- `tests/buddy-cost-optimizer.test.ts` covers cost arithmetic, quality floors, paid approval, missing prices, privacy, reliability, context fit, adapter readiness, prompt compaction, and invalid inputs.
- Unknown prices remain unknown and cannot win the cost-minimum selection.
- Generic token estimates use characters divided by four and are explicitly marked approximate; exact provider tokenizers take precedence when available.
- Oversized prompts trigger retrieval and provenance-preserving compaction. Silent truncation is forbidden.
- Paid providers require explicit per-request approval; automatic paid upgrades remain disabled.
- The selector produces a plan only; it does not claim to execute a provider call.

## Required runtime integration

Every provider adapter and the shared orchestrator must call the same budget planner before dispatch and the same cost calculator after receiving usage. Persist only privacy-reviewed usage metadata: exact provider/model/revision, input/output tokens, measured cost or unknown, task ID, benchmark quality evidence, latency, and approval reference. Do not log raw private prompts by default.

Apply the same task-level budget to all 120 independent model targets and all specialist agents. Training workloads must separately account for GPU/CPU time, memory, storage, checkpoint I/O, and restart overhead; inference token price is not a substitute for training cost.

## Optimization order

1. Reuse approved local retrieval and cached results before another model call.
2. Remove duplicate context and retrieve only relevant source passages.
3. Select the least expensive verified model that clears the task quality and reliability floors.
4. Bound output tokens and stop once the acceptance criteria are satisfied.
5. Batch compatible independent work and reuse shared prefixes where the runtime supports it.
6. Evaluate quantization, speculative decoding, and batching against quality and end-to-end cost baselines.
7. Escalate only when the current route fails a defined quality, capability, or context gate; never silently upgrade to paid service.

## Evidence required before claiming savings

Report baseline and optimized cost per accepted task, input/output tokens per accepted task, quality and safety parity, retry rate, latency, cache hit rate, and hardware consumption. Compare on the same fixtures, exact model revisions, and locked holdouts. No savings percentage is claimed until measured.
