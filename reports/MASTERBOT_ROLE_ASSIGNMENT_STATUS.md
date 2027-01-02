# MasterBot Four-Role Assignment Status

- Structural status: ASSIGNMENTS_CONFIGURED_EXECUTION_BLOCKED
- Canonical MasterBot identities: 65
- Role contracts: 4
- Configured role assignments: 260
- Assignments per MasterBot: 4
- Shared-platform MasterBots included: 20
- Trained MasterBots: 0
- Runtime dispatch enabled: 0
- Sandbox execution enabled: 0

| Role | Assignments |
|---|---:|
| AI_LEAD | 65 |
| COLLABORATIVE | 65 |
| HUMAN_LEAD | 65 |
| ROBOT_LEAD | 65 |

All 260 assignments are distinct role-agent slots bound to the existing 65 independent MasterBot model identities. The four roles do not create 260 new model identities or alter the 65+55 training fleet.

Execution is intentionally blocked: all current MasterBot models remain SPECIFIED_NOT_TRAINED, and runtime dispatch and sandbox execution are disabled. These records are configured assignments, not evidence of trained agents or production-ready behavior.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/learning/masterbot_role_assignments.py](buddy/learning/masterbot_role_assignments.py)
- [tools/build_masterbot_role_assignments.py](tools/build_masterbot_role_assignments.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_masterbot_role_assignments.py](tests/test_masterbot_role_assignments.py)
