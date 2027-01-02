# Buddy Evidence-Priority Learning Queue

## Status
This adds a deterministic priority layer to the existing benchmark training queue. It is planning-only: it does not train models, request teacher calls, create datasets, modify weights, upload checkpoints, or promote models. The 65 MasterBot and 55 domain-division scopes remain independent.

## Priority calculation
Each item receives a score from 0 to 100:
- Failure severity: 35%, highest supplied severity on a 1–5 scale.
- Recurrence: 25%, summed recurrence count capped at 1,000.
- Downstream dependency impact: 25%, dependent count capped at 1,000.
- Mastery gap: 15%, normalized target-minus-score gap.

Component values are included in every output row. Sorting is deterministic: descending score, canonical identity, then benchmark name. Failure-event producers must supply only events from the prior 24-hour observation window; this planner does not relabel stale events as current.

## Inputs
- \`--queue\`: existing benchmark training queue JSON.
- \`--failures\`: optional JSON array containing canonical scope identity, severity, recurrence_count, and failed_count.
- \`--dependencies\`: optional JSON object mapping keys such as \`masterbot:12\` or \`domain_division:python\` to dependent counts.
- \`--out\`: output JSON path.

Missing benchmark score/target remains UNMEASURED, not a fabricated failure. Invalid or duplicate identities fail closed.

## Existing training implementation boundary

The repository already contains `training_college/college_2_supervised_peft/dora_aft.py`, a real DoRA/AFT strategy with optimizer updates, assistant-only label masking, verified dataset/record-set binding, frozen-base checks, private-holdout evaluation, and checkpoint/optimizer/scheduler restore. Its focused CPU contract is `tests/test_dora_aft.py`. This priority queue does not dispatch that strategy: a concrete model loader, authorized dataset manifest and record set, model identity resolution, compute authorization, and run receipt must be supplied by the existing Foundry/Training College lifecycle before a worker can execute.

The canonical 120-model architecture is separately blocked by the recorded parameter-count/topology conflict. Do not route the legacy noncanonical 54M fixture or an unresolved canonical recipe into a training worker.

## Safety invariants
1. No model update or checkpoint promotion occurs.
2. Sealed holdouts remain evaluation-only and are never replay data.
3. Domain evidence never becomes MasterBot evidence.
4. Missing failure evidence is not fabricated.
5. Invalid scores, severity, recurrence, dependency counts, and identities are rejected.
6. Every output explains its priority components.
7. Output is not evidence of training or mastery.

## Run
\`\`\`bash
python -m unittest tests.test_buddy_failure_priority_queue
python tools/buddy_failure_priority_queue.py --queue benchmark-training-queue.json --out benchmark-priority-queue.json
\`\`\`

Optional failure and dependency files may be supplied when their producers emit the documented schemas. Until then, prioritization uses benchmark-gap evidence only.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [tools/buddy_failure_priority_queue.py](../tools/buddy_failure_priority_queue.py); focused test: [tests/test_buddy_failure_priority_queue.py](../tests/test_buddy_failure_priority_queue.py).
