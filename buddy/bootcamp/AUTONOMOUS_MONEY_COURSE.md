# Autonomous Revenue Bootcamp integration

The MON-101 through MON-601 course is registered as shared study material through
`buddy.bootcamp.autonomous_money_course_adapter.AutonomousMoneyCourseAdapter`.
The adapter uses the existing `buddy.learning.study_resource_scheduler`; it does
not introduce a second scheduler or training executor.

## Local validation

```bash
python scripts/export_autonomous_money_course.py
python -m unittest discover -s tests -p 'test_autonomous_money_course*.py' -v
```

The exporter writes the JSONL candidate dataset and course catalog. The adapter
exposes 24 scheduler resources: one core lesson, one practical lab, and two
teach-back prompts for each of the six course tiers. Resource selection creates
a `QUEUED_NOT_EXECUTED` study plan. A learner or authorized worker must complete
sandbox practice, targeted assessment, independent holdout, regression/safety
checks, and evidence recording through the existing Bootcamp lifecycle.

## Rights and training boundaries

The exporter writes candidate JSONL under `data/bootcamp/candidates/`, outside the normal `data/training/` ingestion path, and intentionally marks every row `training_eligible: false`.
The adapter evaluates the existing first-party Bootcamp learning-use policy, but
that policy result is not a training authorization. Before training ingestion,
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
