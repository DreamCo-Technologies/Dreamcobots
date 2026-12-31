"""Public funding and contract source register.

Only official portals and documented APIs are listed. Program names, award
amounts, and deadlines are never invented here. Live SAM.gov calls need a
user-owned API key that must not be committed.
"""

from __future__ import annotations

from typing import Any

PUBLIC_SOURCES: dict[str, dict[str, Any]] = {
    "grants_gov": {
        "title": "Grants.gov",
        "url": "https://www.grants.gov/",
        "api": "https://api.grants.gov/v1/api/search2",
        "api_docs": "https://www.grants.gov/api/common/search2",
        "auth": "none_for_search2",
        "lane": "grants_federal",
    },
    "sam_assistance": {
        "title": "SAM.gov Assistance Listings",
        "url": "https://sam.gov/assistance-listings",
        "lane": "grants_federal",
    },
    "usa_gov_grants_loans": {
        "title": "USA.gov Government grants and loans",
        "url": "https://www.usa.gov/government-grants-and-loans",
        "lane": "grants_federal",
    },
    "simpler_grants": {
        "title": "Simpler.Grants.gov developer docs",
        "url": "https://simpler.grants.gov/developer",
        "lane": "grants_federal",
    },
    "usa_gov_states": {
        "title": "USA.gov State governments",
        "url": "https://www.usa.gov/state-governments",
        "lane": "grants_state",
    },
    "irs_teos": {
        "title": "IRS Tax Exempt Organization Search",
        "url": "https://www.irs.gov/charities-non-profits/search-for-tax-exempt-organizations",
        "lane": "grants_foundation",
    },
    "sba_loans": {
        "title": "SBA loans",
        "url": "https://www.sba.gov/loans/",
        "lane": "loans_sba",
    },
    "sba_lender_match": {
        "title": "SBA Lender Match",
        "url": "https://www.sba.gov/loans/lender-match/",
        "lane": "loans_sba",
    },
    "govloans": {
        "title": "GovLoans.gov",
        "url": "https://www.govloans.gov/",
        "lane": "loans_sba",
    },
    "sam_contracts": {
        "title": "SAM.gov Contract Opportunities",
        "url": "https://sam.gov/content/opportunities",
        "api": "https://api.sam.gov/opportunities/v2/search",
        "api_docs": "https://open.gsa.gov/api/get-opportunities-public-api/",
        "auth": "user_owned_sam_api_key_required",
        "lane": "contracts_sam",
    },
    "apex": {
        "title": "APEX Accelerators",
        "url": "https://www.apexaccelerators.us/",
        "lane": "contracts_sam",
    },
    "usaspending": {
        "title": "USAspending.gov API",
        "url": "https://www.usaspending.gov/",
        "api_docs": "https://api.usaspending.gov/docs/",
        "lane": "contracts_sam",
    },
    "sbir": {
        "title": "SBIR/STTR America's Seed Fund",
        "url": "https://www.sbir.gov/",
        "lane": "grants_federal",
    },
    "hud_grants": {
        "title": "HUD grants information",
        "url": "https://www.hud.gov/hud-partners/grants",
        "lane": "loans_industry",
    },
    "usda_fsa_loans": {
        "title": "USDA Farm Service Agency loan programs",
        "url": "https://www.fsa.usda.gov/resources/loan-programs",
        "lane": "loans_industry",
    },
    "nih_grants": {
        "title": "NIH Grants and Funding",
        "url": "https://grants.nih.gov/",
        "lane": "grants_federal",
    },
    "studentaid": {
        "title": "Federal Student Aid",
        "url": "https://studentaid.gov/",
        "lane": "loans_industry",
    },
}

INDUSTRY_SOURCE_IDS: dict[str, list[str]] = {
    "dreamrealestate": ["hud_grants"],
    "dreamloans": ["hud_grants"],
    "dreamagriculture": ["usda_fsa_loans"],
    "dreamscience": ["nih_grants", "sbir"],
    "dreamhealth": ["nih_grants"],
    "dreameducation": ["studentaid"],
    "dreamresearch": ["nih_grants", "sbir"],
    "dreamcodelab": ["sbir"],
    "dreamaiinfra": ["sbir"],
    "government": ["hud_grants", "usaspending"],
}


def funding_record(industry_id: str, grants_keyword: str) -> dict[str, Any]:
    extra = INDUSTRY_SOURCE_IDS.get(industry_id, [])
    industry_loan_sources = [
        PUBLIC_SOURCES[source_id]
        for source_id in extra
        if PUBLIC_SOURCES[source_id]["lane"] == "loans_industry"
    ]
    industry_grant_sources = [
        PUBLIC_SOURCES[source_id]
        for source_id in extra
        if PUBLIC_SOURCES[source_id]["lane"] == "grants_federal"
    ]
    return {
        "schema": "dreamco.industry_funding.v1",
        "industry_id": industry_id,
        "truth": "These are official discovery portals. A listed source is not an open award, a guaranteed loan, or a won contract. Amounts and deadlines must be read on the source page at the time of use.",
        "production_ready": False,
        "claimable": False,
        "mastered": False,
        "grants": {
            "federal": {
                "status": "source_linked",
                "search_keyword": grants_keyword,
                "sources": [
                    PUBLIC_SOURCES["grants_gov"],
                    PUBLIC_SOURCES["sam_assistance"],
                    PUBLIC_SOURCES["usa_gov_grants_loans"],
                    PUBLIC_SOURCES["simpler_grants"],
                    *industry_grant_sources,
                ],
                "reuse": "stages/09_watchtower/grants_gov_adapter.py",
            },
            "state": {
                "status": "source_linked",
                "sources": [PUBLIC_SOURCES["usa_gov_states"]],
                "note": "Open the official state site from the USA.gov directory. No statewide program list is copied here.",
            },
            "foundation": {
                "status": "unverified",
                "sources": [PUBLIC_SOURCES["irs_teos"]],
                "note": "IRS TEOS can confirm tax-exempt status. Current foundation opportunities must be read on the foundation's own site. Commercial foundation directories are not copied.",
            },
        },
        "loans": {
            "sba": {
                "status": "source_linked",
                "sources": [
                    PUBLIC_SOURCES["sba_loans"],
                    PUBLIC_SOURCES["sba_lender_match"],
                    PUBLIC_SOURCES["govloans"],
                ],
            },
            "industry": {
                "status": "source_linked" if industry_loan_sources else "unverified",
                "sources": industry_loan_sources,
                "note": (
                    None
                    if industry_loan_sources
                    else "No industry-specific official lender page was verified for this industry. Use SBA Lender Match and the administering agency site. Do not invent lender names or rates."
                ),
            },
        },
        "contracts": {
            "sam_gov": {
                "status": "source_linked",
                "sources": [
                    PUBLIC_SOURCES["sam_contracts"],
                    PUBLIC_SOURCES["apex"],
                    PUBLIC_SOURCES["usaspending"],
                ],
                "note": "SAM.gov Get Opportunities API requires a user-owned API key. No key is stored in this repository.",
            },
            "private_rfp": {
                "status": "unverified",
                "sources": [],
                "note": "There is no official national private-RFP API in this pack. Use a buyer-published notice or a user-supplied document. Do not scrape restricted portals.",
            },
        },
        "prohibited": [
            "invented_program_names",
            "invented_award_amounts",
            "invented_deadlines",
            "copied_restricted_directory_data",
            "committed_api_keys",
        ],
    }
