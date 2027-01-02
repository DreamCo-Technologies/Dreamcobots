# Human, robotics and four-category Bootcamp coverage

## Four-category scorecard

The shared scorecard contract is `config/buddy-bootcamp-coverage-scorecard.schema.json`; event records follow `config/buddy-bootcamp-coverage-event.schema.json` and are aggregated by `tools/build_bootcamp_coverage_scorecard.py`. Each event points to a JSON evidence artifact and includes its SHA-256; the builder confines evidence paths to the repository, checks the digest, and checks that artifact fields agree with the event. Rights-approved events also require reviewer ID, timestamp and approval reference. The upstream governance system must authenticate reviewer identity—the scorecard builder does not claim to do so. Every report separates:

1. **Software** — code, digital systems, tests and software sandboxes.
2. **AI** — model/data tasks, inference, evaluation and authorized training workflows.
3. **Human** — cognitive, interpersonal, professional and physical/sensor-dependent human work.
4. **Robot** — embodied perception, planning, control, actuation and safety.

Coverage is measured from versioned task/playbook/contract records. A missing denominator is reported as `null` / `not_measured`, never as 0% or 100%. Catalog presence, generated drafts and planned integrations are not completion evidence. The daily repository cycle now publishes the scorecard. The Markdown-to-Code Gap Audit and daily lesson planner are not yet proven to emit events automatically; until those producers are wired and tested, missing categories correctly remain `not_measured`.

## Capability mastery curriculum — Section K addendum

Section K must classify each capability across these non-interchangeable execution categories:

- Human cognitive/digital: judgment, communication, research, documentation and supervised digital operations.
- Human physical/sensor-dependent: work requiring direct human perception, dexterity, mobility, presence or licensed professional action.
- AI digital: bounded research, analysis, generation, prediction and tool execution under explicit permissions.
- Robot/embodied: sensor-grounded perception, state estimation, planning, control and physical actuation.

A capability may span multiple categories, but each action has one accountable actor, a risk classification, explicit handoff conditions and evidence. AI planning does not authorize physical execution. Human oversight is not a substitute for a validated physical safety system.

## Human occupational playbooks

`config/buddy-occupational-playbook.schema.json` defines the minimum record. O*NET task records must be pinned to a source release and classified before authoring. For AI-assistive and bounded-automation tasks, the playbook must include an original workflow guide, evidence-backed current tools, exact human approval points, a safe sandbox, target/holdout/regression benchmarks and rights evidence. Do not infer professional competence or license eligibility from generated guides.

Consented professional demonstrations flow through the existing professional-training governance path only after consent scope, purpose, retention, source rights and privacy review. A demonstration is a training candidate, not automatic permission to train model weights. Human-only and physical tasks remain human-led unless separately validated.

## Robotics first-class track

`config/buddy-robotics-track.json` defines eight initial contracts: perception, localization, navigation, manipulation, motion control, emergency stop, human-robot handoff and sensor health. The loop is perception → state estimation → planning → control → verification.

Simulation-first is mandatory. DreamCity is the preferred sandbox only after repository asset inventory and adapter verification; until then the status remains pending and an approved simulator adapter must be supplied. Hardware actuation stays disabled by default. Safety-critical tests require state transitions, sensor inputs, control outputs, fault injection, unseen scenarios and regression evidence. Pure language-model scoring cannot pass a robotics benchmark.

## Unification and promotion

All new capabilities should enter through the existing task-learning/professional-training route once the actual implementation paths are verified. Do not create a parallel router. Every promotion packet requires a capability contract, rights-cleared source or consented demonstration, sandbox evidence, target benchmark, unseen holdout, regression result, evidence schema and accountable human approval. Missing evidence blocks promotion.

## Initial division ownership

- DreamRobotics: embodied systems, sensorimotor primitives, simulation and robot safety.
- DreamAIInfra: perception models, multimodal policies, model evaluation and learning algorithms.
- DreamManufacturing: industrial automation, inspection, cobot workflows and production safety.
- DreamCodeLab: simulation adapters, control software, CI and reproducible benchmarks.

The existing 55-domain / 65-MasterBot ownership crosswalk remains authoritative. These owners are proposed track responsibilities, not new divisions or automatic reassignment of existing bots.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [tools/build_bootcamp_coverage_scorecard.py](../tools/build_bootcamp_coverage_scorecard.py); focused test: [tests/test_bootcamp_coverage_scorecard.py](../tests/test_bootcamp_coverage_scorecard.py).
