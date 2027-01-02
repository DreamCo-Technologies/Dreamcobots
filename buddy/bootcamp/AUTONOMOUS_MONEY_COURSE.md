# Autonomous Revenue Bootcamp integration

The MON-101 through MON-601 course is registered in the canonical
`config/buddy-course-track-registry.json` and loaded by
`buddy.learning.course_track_registry`. Its parser creates 24 stable course
resources (one lesson, one lab, and two teach-back prompts for each tier).
The canonical registry uses the existing shared study scheduler; this course
does not introduce a second scheduler or training executor.

## Local validation

```bash
python scripts/export_autonomous_money_course.py
python -m unittest discover -s tests -p 'test_autonomous_money_course*.py' -v
```

The exporter writes the JSONL candidate dataset and course catalog. The course
track registry loads the six tiers as 24 owner-review resources. They remain
hidden from learner routing (`learner_visible: false`) until review is approved.
After approval, the existing Bootcamp scheduler and evidence lifecycle own
selection, sandbox practice, targeted assessment, independent holdout,
regression/safety checks, and progress recording.

## Rights and training boundaries

The exporter writes candidate JSONL under `data/bootcamp/candidates/`, outside the normal `data/training/` ingestion path, and intentionally marks every row `training_eligible: false`.
The existing first-party Bootcamp learning-use policy is a standalone helper;
the course parser and exporter do not currently invoke it. A future admission
workflow must explicitly evaluate the policy and record its result, but even an
eligible policy result is not a training authorization. Before training ingestion,
the asset still needs verified ownership/contributor rights, safety and privacy
review, and acceptance by DatasetHub's existing clean-room registration path.
Actual weight training additionally requires all five prerequisites in
`buddy.training.training_gate.TrainingReadinessGate`: authorized dataset,
private holdout, signed training ticket, compute lease, and verified isolated
worker. No course export, resource selection, or scheduler plan changes model
weights or grants mastery.

## Commercial action boundaries

This course is educational content. It is not legal advice, a live revenue
scanner, a sales agent, a payment integration, or proof of commercial rights.
External outreach, spending, contract acceptance/signature, account changes,
and publishing require a separate explicit human approval for the exact action.
Legal topics are review prompts; verify current primary sources and applicable
jurisdictions before operational use.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/bootcamp/autonomous_money_course.py](buddy/bootcamp/autonomous_money_course.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_autonomous_money_course.py](tests/test_autonomous_money_course.py)
