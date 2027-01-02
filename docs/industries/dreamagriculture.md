# DreamAgriculture industry pack

Support crop, livestock, and farm-finance planning from supplied field records. Serves: farm operators and ag advisors Boundary: Does not prescribe pesticides or guarantee yield.

Lifecycle state: Implemented. production_ready, claimable, and mastered remain false.

Workflow: collect a sourced record, reject prohibited signals, run the offline calculator, and hold the packet unless jurisdiction review and human approval are both present.

Calculator: Input cost per acre. Planning numbers are not earned income, a grant award, a loan offer, or a won contract.

Federal grants: [Grants.gov](https://www.grants.gov/), [SAM.gov Assistance Listings](https://sam.gov/assistance-listings), [USA.gov Government grants and loans](https://www.usa.gov/government-grants-and-loans), [Simpler.Grants.gov developer docs](https://simpler.grants.gov/developer). State grants: [USA.gov state governments](https://www.usa.gov/state-governments). Foundation grants: [IRS Tax Exempt Organization Search](https://www.irs.gov/charities-non-profits/search-for-tax-exempt-organizations); status unverified. SBA loans: [SBA loans](https://www.sba.gov/loans/) and [Lender Match](https://www.sba.gov/loans/lender-match/). Industry loans: source_linked. See the linked official agency pages. Federal contracts: [SAM.gov Contract Opportunities](https://sam.gov/content/opportunities). Private RFPs: unverified. Never invent program names, amounts, or deadlines.

Allowed signals: drought_index_public, storage_capacity_gap, input_price_change. Prohibited signals: farmer_medical, family_hardship. Approval gates: chemical_application, equipment_purchase.

Workspace: `website/industry-dreamagriculture.html`.

Repository traceability: [shared offline engine](../../buddy/industries/engine.py) and [industry parity and offline guardrail tests](../../tests/test_industry_parity.py). The test suite checks pack structure, sample-input arithmetic, signal policy and human-review gates on synthetic records for each canonical industry. A reference to this test is not evidence that it passed, that a live source is connected, or that the industry has a production-ready service or trained model.
