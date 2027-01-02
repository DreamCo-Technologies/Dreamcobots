# 55 division specialist course drafts

This curriculum pack turns the canonical `DIVISION_DOMAIN_PROFILES` into 55 original specialist course drafts. Every division keeps its own purpose, users, outcome, boundary, and focus areas. Each focus area receives an ordered specialist unit with learning objectives, source/tool discovery, workflow mapping, a synthetic lab, assessment, and evidence requirements.

## Course structure

- Shared prerequisites: AI literacy, research/evidence, privacy/security, and task-specific prerequisites.
- One specialist unit per canonical focus area.
- One end-to-end synthetic capstone per division.
- Human review, source provenance, and unseen transfer are required before any mastery claim.

## Ownership boundary

The course is authored for each canonical domain profile, not collapsed into a MasterBot. The 55-domain/65-MasterBot identity crosswalk is owner-approved and identity-attested: 45 primary links, 10 collaborator links, 20 shared-platform MasterBots, and zero unresolved mappings. This mapping approval does not authorize privileged task execution, model-weight training, or production promotion; those remain separately gated.

## Completion boundary

All courses and units remain drafts. The pack does not contain verified professional procedures for every jurisdiction, completed labs, scored results, or learner mastery.

## Validate

```bash
python -m pytest -q tests/test_buddy_division_specialist_courses.py
python tools/validate_buddy_division_specialist_courses.py
```

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/validate_buddy_division_specialist_courses.py](tools/validate_buddy_division_specialist_courses.py)
- [tools/audit_division_specialist_course_readiness.py](tools/audit_division_specialist_course_readiness.py)
- [tools/build_buddy_division_curricula.py](tools/build_buddy_division_curricula.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
