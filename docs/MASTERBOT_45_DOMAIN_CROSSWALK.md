# Owner-approved 55-domain / 65-MasterBot crosswalk

## Current canonical status

The canonical machine-readable crosswalk is
`config/generated/masterbot-55-domain-crosswalk.json`. Its owner-approved,
identity-attested mapping contains:

| Relationship | Count |
|---|---:|
| Domain profiles with primary MasterBot links | 45 |
| Domain profiles with collaborator links | 10 |
| Shared-platform MasterBots | 20 |
| Total independent domain profiles | 55 |
| Total independent MasterBot lanes | 65 |
| Unresolved domain mappings | 0 |
| Unresolved MasterBot mappings | 0 |

The 10 collaborator-linked domain profiles remain separate domain identities
and separate training targets. They are not collapsed into the 65 MasterBots.
The 20 shared-platform MasterBots remain separate lanes and are available as
shared platform capabilities; they are not invented primary owners for the
55 domain profiles.

## Approval and safety boundary

The crosswalk records an owner approval and GitHub identity attestation. It is
an identity and traceability decision, not a cryptographic signature and not a
training-rights grant.

- Exact-name matches without explicit owner approval remain proposals.
- No fuzzy or keyword-based ownership mapping is allowed.
- An approved mapping does not itself authorize privileged runtime routing,
  private dataset access, model-weight training, distillation, mastery, or
  production promotion.
- Each runtime route still requires implementation, authorization, sandbox
  verification, safety/regression checks, and immutable evidence.
- Each of the 120 model targets still requires its own lawful data lineage,
  training/evaluation receipts, benchmark evidence, and rollback record.

## Generator and validation

Run:

```bash
python tools/build_masterbot_division_crosswalk.py
python tools/build_masterbot_division_crosswalk.py --check
python -m unittest tests.test_masterbot_division_crosswalk
python tools/validate_buddy_division_masterbot_learning_paths.py
```

The learning-path validator compares every domain and MasterBot mapping to the
approved crosswalk. It rejects stale proposal-only mappings, missing owner
approval records, duplicate IDs, unresolved mappings, and count drift.

## Relationship to curricula

The crosswalk does not mark any curriculum complete. The 55 specialist course
artifacts remain draft-generated and sandbox-only pending authored lessons,
rights review, labs, capstones, rubrics, holdouts, and evidence. The seven-stage
learning-path template is also not yet a complete LEARN/BUILD/TRAIN/EVALUATE/
DEPLOY/MONITOR/IMPROVE/TEACH pathway. These are separate acceptance gates.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_masterbot_division_crosswalk.py](tools/build_masterbot_division_crosswalk.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
