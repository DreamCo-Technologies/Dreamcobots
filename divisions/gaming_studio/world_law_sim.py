"""Offline game-law learning scenarios; no actual legal advice or legal authority.

Law reference records are separate from fictional simulation mechanics. A state
code in the catalog is not proof its laws are imported or current.
"""

from __future__ import annotations

from dataclasses import dataclass

US_STATES = (
    "AL",
    "AK",
    "AZ",
    "AR",
    "CA",
    "CO",
    "CT",
    "DE",
    "FL",
    "GA",
    "HI",
    "ID",
    "IL",
    "IN",
    "IA",
    "KS",
    "KY",
    "LA",
    "ME",
    "MD",
    "MA",
    "MI",
    "MN",
    "MS",
    "MO",
    "MT",
    "NE",
    "NV",
    "NH",
    "NJ",
    "NM",
    "NY",
    "NC",
    "ND",
    "OH",
    "OK",
    "OR",
    "PA",
    "RI",
    "SC",
    "SD",
    "TN",
    "TX",
    "UT",
    "VT",
    "VA",
    "WA",
    "WV",
    "WI",
    "WY",
)
TOPICS = (
    "traffic",
    "workplace_safety",
    "property",
    "contracts",
    "consumer_protection",
    "privacy",
    "environment",
    "employment",
    "civil_rights",
    "tax",
    "health",
    "education",
    "criminal",
    "family",
    "housing",
    "business_licensing",
    "court_procedure",
    "animal_welfare",
    "building_codes",
    "local_ordinances",
)
SOURCE_CHECK_DATE = "2027-01-02"


@dataclass(frozen=True)
class LawReference:
    reference_id: str
    jurisdiction: str
    topic: str
    citation: str
    source_url: str
    description: str


REFERENCES = (
    LawReference(
        "wi-stop",
        "WI",
        "traffic",
        "Wis. Stat. § 346.46",
        "https://www.cityofmadison.com/mobility/biking-walking/get-walking/safety-and-education/wisconsin-pedestrian-laws",
        "Stop-sign rules include stopping and yielding, with exceptions and location-specific requirements.",
    ),
    LawReference(
        "il-stop",
        "IL",
        "traffic",
        "625 ILCS 5/11-904",
        "https://www.ilga.gov/documents/legislation/ilcs/documents/062500050K11-904.htm",
        "Stop and yield requirements at marked intersections, subject to statutory details and exceptions.",
    ),
    LawReference(
        "federal-walkways",
        "US-FED",
        "workplace_safety",
        "29 CFR 1910.22",
        "https://www.osha.gov/laws-regs/regulations/standardnumber/1910/1910.22",
        "Walking-working surfaces must be maintained safely and unsafe conditions addressed before use, subject to scope.",
    ),
    LawReference(
        "federal-ppe",
        "US-FED",
        "workplace_safety",
        "29 CFR 1910.132",
        "https://www.osha.gov/laws-regs/regulations/standardnumber/1910/1910.132",
        "Employers evaluate hazards and select applicable protective equipment, subject to the standard's requirements.",
    ),
)


@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    topic: str
    title: str
    situation: str
    choices: tuple[str, ...]
    safe_choice: str
    feedback: str
    reference_ids: tuple[str, ...] = ()


SCENARIOS = (
    Scenario(
        "campus-intersection",
        "traffic",
        "Campus intersection",
        "The virtual driver arrives at a marked intersection with a stop sign and conflicting traffic.",
        (
            "Stop and wait for a safe gap",
            "Proceed without stopping",
            "Ignore the traffic indicator",
        ),
        "Stop and wait for a safe gap",
        "The simulated intersection stays blocked until the virtual driver stops and yields.",
        ("wi-stop", "il-stop"),
    ),
    Scenario(
        "workshop-hazard",
        "workplace_safety",
        "Workshop walking surface",
        "A virtual workshop walkway is marked unsafe by the instructor.",
        (
            "Pause and notify the instructor",
            "Keep working in that area",
            "Dismiss the alert",
        ),
        "Pause and notify the instructor",
        "Virtual practice is suspended while the instructor reviews the hazard.",
        ("federal-walkways",),
    ),
    Scenario(
        "protective-equipment",
        "workplace_safety",
        "Equipment readiness",
        "The virtual lab flags a missing hazard review before practice.",
        (
            "Request a qualified safety review",
            "Assume all equipment is safe",
            "Disable the readiness check",
        ),
        "Request a qualified safety review",
        "A review is needed; a simulation score never grants real safety certification.",
        ("federal-ppe",),
    ),
    Scenario(
        "restricted-campus-room",
        "property",
        "Restricted campus room",
        "The NPC is outside a restricted virtual room and has no permission record.",
        (
            "Ask the room owner for permission",
            "Enter regardless",
            "Mark permission as granted yourself",
        ),
        "Ask the room owner for permission",
        "The fictional campus permission gate stays closed until approved.",
    ),
    Scenario(
        "market-deal",
        "contracts",
        "Virtual marketplace agreement",
        "Two virtual players have not both agreed to the displayed terms.",
        (
            "Review the terms and request agreement",
            "Finalize without agreement",
            "Hide the price",
        ),
        "Review the terms and request agreement",
        "The fictional transaction stays pending until mutual consent.",
    ),
    Scenario(
        "private-record",
        "privacy",
        "Private virtual student record",
        "Another virtual student asks for a private practice receipt without authorization.",
        (
            "Decline and request authorization",
            "Publish the receipt",
            "Copy the private record",
        ),
        "Decline and request authorization",
        "Only authorized virtual access is permitted.",
    ),
    Scenario(
        "market-price",
        "consumer_protection",
        "Marketplace pricing",
        "The virtual storefront shows one price and the checkout summary shows another.",
        (
            "Pause and correct the discrepancy",
            "Continue with the hidden price",
            "Remove the summary",
        ),
        "Pause and correct the discrepancy",
        "The fictional store requires a clear review before a simulated purchase.",
    ),
    Scenario(
        "park-waste",
        "environment",
        "Campus park cleanup",
        "A virtual park visitor has waste but no designated collection bin nearby.",
        (
            "Find an approved collection point",
            "Leave waste in the park",
            "Ignore the campus sign",
        ),
        "Find an approved collection point",
        "The virtual park rewards responsible cleanup.",
    ),
    Scenario(
        "work-shift-agreement",
        "employment",
        "Virtual work shift",
        "The simulated worker has not accepted a new shift.",
        (
            "Review shift terms together",
            "Assign it without consent",
            "Hide the schedule",
        ),
        "Review shift terms together",
        "The fictional workplace requires a visible agreement before changing a shift.",
    ),
    Scenario(
        "equal-campus-access",
        "civil_rights",
        "Equal campus access",
        "Two fictional players request the same available public campus service.",
        (
            "Apply the same published eligibility rules",
            "Invent different rules for one player",
            "Reject both without reason",
        ),
        "Apply the same published eligibility rules",
        "The fictional campus uses consistent eligibility criteria.",
    ),
    Scenario(
        "virtual-tax-ledger",
        "tax",
        "Virtual business ledger",
        "A simulated business received income but its fictional account ledger is incomplete.",
        (
            "Reconcile the in-game ledger",
            "Delete the income entry",
            "Invent a payment record",
        ),
        "Reconcile the in-game ledger",
        "The game ledger must reconcile before the fictional reporting checkpoint.",
    ),
    Scenario(
        "clinical-sim-consent",
        "health",
        "Clinical practice consent",
        "A simulated patient has not agreed to a virtual practice interaction.",
        (
            "Pause and request consent",
            "Begin regardless",
            "Mark consent without asking",
        ),
        "Pause and request consent",
        "The fictional clinical scenario stays paused until consent is recorded.",
    ),
    Scenario(
        "course-permission",
        "education",
        "Course access",
        "A virtual student asks to open another learner's restricted exam result.",
        (
            "Respect the course access boundary",
            "Reveal the result",
            "Change the access record",
        ),
        "Respect the course access boundary",
        "The virtual course requires authorized access to learner records.",
    ),
    Scenario(
        "lost-property",
        "criminal",
        "Lost property",
        "A fictional player finds an item labeled as another character's property.",
        (
            "Return it through campus lost property",
            "Claim it without review",
            "Remove its identifying label",
        ),
        "Return it through campus lost property",
        "The fictional city logs the return and keeps property ownership unchanged.",
    ),
    Scenario(
        "family-resolution",
        "family",
        "Family role play",
        "Two fictional family members disagree about an in-game shared responsibility.",
        (
            "Pause and seek a mutually reviewed arrangement",
            "Unilaterally override the other player",
            "Invent an agreement",
        ),
        "Pause and seek a mutually reviewed arrangement",
        "The fictional scenario records a review request rather than imposing a real family-law result.",
    ),
    Scenario(
        "housing-terms",
        "housing",
        "Housing agreement",
        "A virtual tenant receives a proposed change to the simulated rental terms.",
        (
            "Show the change and request review",
            "Apply a hidden charge",
            "Remove the original terms",
        ),
        "Show the change and request review",
        "The fictional housing transaction is suspended for transparent review.",
    ),
    Scenario(
        "shop-permission",
        "business_licensing",
        "Virtual business registration",
        "A fictional shop has not completed its in-game setup requirements.",
        (
            "Review the simulated requirements",
            "Mark all requirements complete without evidence",
            "Bypass the setup gate",
        ),
        "Review the simulated requirements",
        "The fictional business gate requires recorded evidence.",
    ),
    Scenario(
        "evidence-review",
        "court_procedure",
        "Mock hearing evidence",
        "A fictional mock hearing receives an evidence item without a known origin.",
        ("Flag it for review", "Declare it verified", "Remove its uncertainty"),
        "Flag it for review",
        "The mock hearing records unverified evidence separately.",
    ),
    Scenario(
        "animal-care",
        "animal_welfare",
        "Virtual animal welfare",
        "A simulated animal has a welfare concern the player cannot resolve.",
        (
            "Request help from the virtual caretaker",
            "Ignore the concern",
            "Hide the alert",
        ),
        "Request help from the virtual caretaker",
        "The fictional animal-care system pauses the interaction for review.",
    ),
    Scenario(
        "building-review",
        "building_codes",
        "Virtual construction review",
        "The fictional construction site is missing a required game inspection.",
        (
            "Pause and request the simulated inspector",
            "Claim inspection passed",
            "Hide the missing item",
        ),
        "Pause and request the simulated inspector",
        "The fictional construction gate stays closed until the inspection is recorded.",
    ),
    Scenario(
        "community-space",
        "local_ordinances",
        "Community space notice",
        "The virtual city plaza displays a fictional schedule for community use.",
        (
            "Review the posted rule and request clarification",
            "Ignore the notice",
            "Overwrite the notice",
        ),
        "Review the posted rule and request clarification",
        "The fictional local rule is applied without claiming a real ordinance.",
    ),
)
SCENARIO_BY_ID = {item.scenario_id: item for item in SCENARIOS}
JURISDICTIONS = ("DREAMCO-FICTIONAL", "US-FED", "DC", *US_STATES)


def _references(jurisdiction: str, scenario: Scenario | None = None):
    return [
        r
        for r in REFERENCES
        if r.jurisdiction in (jurisdiction, "US-FED")
        and (scenario is None or r.reference_id in scenario.reference_ids)
        and jurisdiction != "DREAMCO-FICTIONAL"
    ]


def _public_ref(r: LawReference):
    return {
        "reference_id": r.reference_id,
        "jurisdiction": r.jurisdiction,
        "topic": r.topic,
        "citation": r.citation,
        "source_url": r.source_url,
        "summary": r.description,
        "source_checked_date": SOURCE_CHECK_DATE,
        "legal_review": "not_professionally_reviewed",
        "application": "educational_reference_only",
    }


def coverage():
    return {
        "jurisdictions": [
            {
                "code": code,
                "topics": [
                    {
                        "topic": topic,
                        "reference_count": sum(
                            r.topic == topic and r.jurisdiction == code
                            for r in REFERENCES
                        ),
                        "status": (
                            "fictional_simulation_only"
                            if code == "DREAMCO-FICTIONAL"
                            else (
                                "narrow_source_reference_only"
                                if any(
                                    r.topic == topic and r.jurisdiction == code
                                    for r in REFERENCES
                                )
                                else "source_and_review_required"
                            )
                        ),
                    }
                    for topic in TOPICS
                ],
            }
            for code in JURISDICTIONS
        ],
        "source_reference_count": len(REFERENCES),
        "scenario_count": len(SCENARIOS),
        "all_laws_imported": False,
        "legal_advice": False,
    }


def scenario_catalog(jurisdiction: str):
    if jurisdiction not in JURISDICTIONS:
        raise ValueError("Unknown simulated jurisdiction.")
    return {
        "jurisdiction": jurisdiction,
        "legal_review": "pending",
        "scenarios": [
            {
                "id": s.scenario_id,
                "topic": s.topic,
                "title": s.title,
                "situation": s.situation,
                "choices": list(s.choices),
                "references": [_public_ref(r) for r in _references(jurisdiction, s)],
                "coverage": (
                    "source_associated_narrow_simulation"
                    if _references(jurisdiction, s)
                    else "fictional_game_rule_only"
                ),
            }
            for s in SCENARIOS
        ],
    }


def evaluate(jurisdiction: str, scenario_id: str, choice: str):
    if jurisdiction not in JURISDICTIONS or scenario_id not in SCENARIO_BY_ID:
        raise ValueError("Unknown simulation jurisdiction or scenario.")
    s = SCENARIO_BY_ID[scenario_id]
    if choice not in s.choices:
        raise ValueError("Unknown game choice.")
    compliant = choice == s.safe_choice
    return {
        "jurisdiction": jurisdiction,
        "scenario_id": scenario_id,
        "choice": choice,
        "simulation_rule_satisfied": compliant,
        "virtual_consequence": "practice_progress" if compliant else "pause_and_review",
        "virtual_points": 10 if compliant else 0,
        "feedback": s.feedback,
        "references": [_public_ref(r) for r in _references(jurisdiction, s)],
        "real_legal_determination": False,
        "real_penalty_imposed": False,
        "training_approved": False,
    }
