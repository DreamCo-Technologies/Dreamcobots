# Buddy Funding Proposal Generator

## Purpose

buddy/finance/proposal_generator.py creates deterministic, evidence-bound first drafts for grant narratives, SBA/business-loan request summaries, B2B statements of work and government-contract SOWs.

## Input and truth controls

The caller supplies a structured facts object. The generator returns the exact missing field list and no draft when required facts are absent. Grant budget line items must sum exactly to the requested amount. Contract payment milestones must sum exactly to the stated price. SBA summaries calculate an illustrative cash-flow/debt-service ratio only from supplied figures and preserve negative cash flow rather than concealing it.

Evidence references are caller-supplied and explicitly marked not independently verified. The generator does not infer eligibility, guarantee an award, make lender decisions, invent revenue or outcomes, submit applications, bid, negotiate, sign or accept contracts.

## Supported proposal types

- grant: applicant, program, problem, target population, activities, outcomes, evaluation, timeline, sustainability and reconciled budget.
- sba_loan: applicant, requested amount, use of funds, repayment source, revenue, cash flow, debt service, collateral, owner injection and business history.
- b2b_sow: buyer/provider, scope, deliverables, acceptance, schedule, price, reconciled payment milestones, assumptions, exclusions and change control.
- govcon_sow: the B2B SOW fields plus solicitation/award ID and contract vehicle.

## Output boundary

A completed draft is marked draft_ready_for_human_review. No external submission is performed. Professional review is required before use, and all factual claims must be checked against the referenced evidence.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/validate_buddy_lora_proposal.py](tools/validate_buddy_lora_proposal.py)
- [buddy/finance/proposal_generator.py](buddy/finance/proposal_generator.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_funding_proposal_generator.py](tests/test_funding_proposal_generator.py)
- [tests/test_validate_buddy_lora_proposal.py](tests/test_validate_buddy_lora_proposal.py)
