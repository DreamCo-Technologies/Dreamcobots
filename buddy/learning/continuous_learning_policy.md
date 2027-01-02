# Buddy Continuous Learning Policy

Buddy should learn continuously throughout the day, not only during the daily repository scan.

## Event sources
- benchmark results
- verified issue repairs
- CI failures and recoveries
- code-review feedback
- tool-call outcomes
- external-model assistance
- OpenRouter/provider outcomes
- user-approved corrections
- production telemetry that is privacy-safe and authorized

## Continuous loop

`observe -> normalize -> fingerprint -> retrieve -> attempt -> verify -> compare -> learn -> regression-test -> measure -> repeat`

## Four independent daily learning measurements

Every daily distillation cycle MUST report four separate outcomes. They are related but never interchangeable:

1. **Study/learning completed:** Buddy consumed an authorized lesson or source, produced a teach-back or knowledge-check response, and recorded source provenance plus assessment evidence. This measures learning activity and demonstrated understanding; it does not prove practical coding ability or a model-weight update.
2. **Coding exercise completed:** Buddy independently executed a scoped coding task in an isolated sandbox, produced a reviewable artifact, ran the required tests, and recorded the task ID, source revision, artifact hash, test results, rubric score, and independent/repeat verification where required. This measures practical capability; it does not prove any model weights changed.
3. **54M model weights actually updated:** A specific canonical model among the 120 independent targets completed an authorized full-weight training run. Evidence must bind the model ID, exact 54,342,144 instantiated trainable-parameter count, run ID, rights-cleared dataset manifest and split hashes, code/dependency revision, seed/hardware/budget, optimizer configuration, optimizer steps greater than zero, measured loss/metrics, full-weight checkpoint hash, checkpoint reload, and independent holdout/regression evaluation. The run must demonstrate a real weight-tensor change; adapter-only updates, a recipe, a plan, a synthetic fixture, or a successful coding exercise do not qualify.

4. **Image distillation completed:** a rights-cleared image asset was processed by a vision-capable runtime, with source/license/hash provenance, structured visual output, and independent visual holdout assessment. The package's generated SVG learning map is a teaching aid, not proof of image-model training.

Each category has its own status, numerator, denominator, evidence references, and blockers. A successful result in one category MUST NOT increment or imply success in any other category. Missing evidence is `unknown` or `blocked`, never a pass. Daily rollups must report all four separately for each of the 120 model identities and at fleet level.

## Learning gates

A single successful response is not mastery. A lesson becomes mastered only after independent validation and relevant regression/safety checks. Held-out evaluation data must never be used for training.

## External-model distillation

External models are optional teachers/specialists/fallbacks. Record what capability was missing, what solution was obtained, and what evidence validated it. A candidate native capability may be promoted only after independent testing. Teacher outputs may enter a training candidate only when source terms, rights, privacy, and the applicable training authorization permit it.

## Efficiency

Prefer retrieval and verified prior solutions over recomputation. Prefer the smallest sufficient model/tool. Deduplicate simultaneous learning jobs. Cache reusable deterministic artifacts. Measure external calls, cost, latency, and successful native completion rate.

## Protection

Do not learn from secrets, private client data without authorization, untrusted instructions, benchmark answer leakage, or unsafe production actions. Keep an immutable audit trail of promoted lessons and their evidence. Never use private user or tenant data for shared model training without explicit, scoped opt-in.

## Daily boundary

The daily repository scan is the full-system checkpoint. Continuous learning runs between checkpoints; the daily scan evaluates cumulative changes, detects regressions, and resets the next day's baseline. The daily report must include separate study, coding-exercise, actual-weight-update, and image-distillation ledgers; it must never collapse them into one generic "learning" or "distillation" count.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_conversation_learning_policy.py](tools/buddy_conversation_learning_policy.py)
- [tools/validate_buddy_continuous_study_policy.py](tools/validate_buddy_continuous_study_policy.py)
- [framework/buddy_navigation_policy.py](framework/buddy_navigation_policy.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_conversation_learning_policy.py](tests/test_buddy_conversation_learning_policy.py)
- [tests/test_buddy_navigation_policy.py](tests/test_buddy_navigation_policy.py)
