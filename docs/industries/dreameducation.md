# DreamEducation industry pack

Plan lessons, practice, and checks for a named learner goal. Serves: teachers, tutors, and self-learners Boundary: Does not issue accredited credentials.

Lifecycle state: Implemented. production_ready, claimable, and mastered remain false.

Workflow: collect a sourced record, reject prohibited signals, run the offline calculator, and hold the packet unless jurisdiction review and human approval are both present.

Calculator: Practice accuracy. Planning numbers are not earned income, a grant award, a loan offer, or a won contract.

Federal grants: [Grants.gov](https://www.grants.gov/), [SAM.gov Assistance Listings](https://sam.gov/assistance-listings), [USA.gov Government grants and loans](https://www.usa.gov/government-grants-and-loans), [Simpler.Grants.gov developer docs](https://simpler.grants.gov/developer). State grants: [USA.gov state governments](https://www.usa.gov/state-governments). Foundation grants: [IRS Tax Exempt Organization Search](https://www.irs.gov/charities-non-profits/search-for-tax-exempt-organizations); status unverified. SBA loans: [SBA loans](https://www.sba.gov/loans/) and [Lender Match](https://www.sba.gov/loans/lender-match/). Industry loans: source_linked. See the linked official agency pages. Federal contracts: [SAM.gov Contract Opportunities](https://sam.gov/content/opportunities). Private RFPs: unverified. Never invent program names, amounts, or deadlines.

Allowed signals: missing_prerequisite, practice_gap, source_unlicensed. Prohibited signals: student_disability_detail. Approval gates: grade_release, credential_claim.

Workspace: `website/industry-dreameducation.html`.

Repository traceability: [shared offline engine](../../buddy/industries/engine.py) and [industry parity and offline guardrail tests](../../tests/test_industry_parity.py). The test suite checks pack structure, sample-input arithmetic, signal policy and human-review gates on synthetic records for each canonical industry. A reference to this test is not evidence that it passed, that a live source is connected, or that the industry has a production-ready service or trained model.
