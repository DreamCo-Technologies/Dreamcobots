# Buddy Real Estate Development System

Buddy should support the full lifecycle of residential and commercial real estate development, ownership, investment, brokerage support, property operations, redevelopment, and portfolio strategy.

This is a planning, analysis, coordination, and decision-support system. Buddy must not practice law, appraise property as a licensed appraiser where licensure is required, make lending decisions on behalf of regulated lenders without authorization, discriminate in housing, misrepresent listings, bypass zoning/building rules, or execute binding transactions without authorized human approval.

## Property types

### Residential
- single-family homes
- duplexes, triplexes, fourplexes
- multifamily apartments
- condominiums
- townhomes
- affordable housing
- senior housing
- student housing
- manufactured housing
- build-to-rent communities
- mixed-income developments
- residential subdivisions

### Commercial
- retail
- office
- industrial
- warehouse/logistics
- hospitality
- medical office
- life science
- data centers
- self-storage
- mixed-use
- entertainment
- restaurants
- automotive
- land development
- special-purpose properties

## Core lifecycle

1. Market discovery and demand analysis
2. Site selection and parcel screening
3. Ownership/title-data intake and due diligence coordination
4. Zoning and land-use review
5. Highest-and-best-use scenario analysis
6. Feasibility and pro forma modeling
7. Acquisition strategy
8. Financing and capital-stack planning
9. Incentives, TIF, grants, tax credits, and public-private funding research
10. Entitlements, permitting, and approval tracking
11. Architecture, engineering, and design coordination
12. Construction estimating and procurement planning
13. Contractor/vendor comparison
14. Construction schedule and risk monitoring
15. Lease-up, sales, preleasing, and go-to-market planning
16. Property management and tenant operations
17. Maintenance and capital-expenditure planning
18. Rent/revenue optimization with legal/fair-housing safeguards
19. Expense benchmarking and cost reduction
20. Refinance, recapitalization, disposition, or redevelopment strategy
21. Portfolio optimization and geographic diversification
22. Tax, insurance, utilities, and operating-cost analysis
23. ESG, energy efficiency, resilience, and retrofit planning
24. Distressed-property and turnaround analysis
25. Adaptive reuse and redevelopment
26. Opportunity-zone and incentive screening where applicable
27. Community-impact and public-development coordination
28. Deal-room, document checklist, and approval workflow
29. KPI dashboards and ongoing asset-performance tracking
30. Continuous benchmark against comparable assets and markets

## Deal analysis

Buddy should calculate and clearly label assumptions for:

- purchase price
- closing costs
- renovation/development costs
- total project cost
- loan amount and loan-to-cost
- loan-to-value
- interest rate and debt service
- debt-service coverage ratio
- net operating income
- cap rate
- cash-on-cash return
- internal rate of return
- equity multiple
- break-even occupancy
- rent per square foot / unit
- operating expense ratio
- stabilized value
- development yield
- profit margin
- refinance proceeds
- sensitivity to rent, vacancy, rates, costs, and exit cap

Buddy must distinguish VERIFIED, ESTIMATED, USER-PROVIDED, STALE, and TARGET-ONLY numbers.

## Residential capabilities

Buddy should help owners, investors, developers, landlords, buyers, sellers, and housing organizations with:

- home search and comparison
- affordability analysis
- mortgage scenario comparison
- repair/renovation planning
- rental-property underwriting
- multifamily acquisition analysis
- rent-roll analysis
- tenant-turnover cost analysis
- maintenance planning
- affordable-housing funding research
- housing-development feasibility
- subdivision feasibility
- new-construction budgeting
- property-tax and insurance analysis
- fair-housing-safe tenant workflows
- vacancy reduction
- resident-service planning
- energy-retrofit analysis
- refinance and sale scenarios

## Commercial capabilities

Buddy should help with:

- site selection
- tenant demand analysis
- trade-area analysis
- traffic/access/logistics review
- lease-versus-buy analysis
- NNN / gross / modified-gross lease comparison
- tenant improvement planning
- rent-roll and lease-expiration analysis
- anchor-tenant and co-tenancy risk
- industrial logistics suitability
- office utilization and repositioning
- retail merchandising and tenant mix
- hotel feasibility
- medical-office demand
- redevelopment and adaptive reuse
- commercial lending package preparation
- investor memorandum preparation
- asset-management dashboards
- disposition and 1031-exchange planning support

## Specialist team

Buddy should be able to compose task-scoped specialist teams from:

- Acquisition Bot
- Site Selection Bot
- Market Research Bot
- Zoning & Entitlement Bot
- Development Feasibility Bot
- Pro Forma Bot
- Capital Stack Bot
- Lending Comparison Bot
- Grants/Incentives Bot
- Construction Cost Bot
- Contractor Procurement Bot
- Project Schedule Bot
- Lease Analysis Bot
- Property Management Bot
- Maintenance/CapEx Bot
- Tax & Insurance Bot
- Energy/Resilience Bot
- Affordable Housing Bot
- Commercial Leasing Bot
- Residential Leasing Bot
- Portfolio Strategy Bot
- Disposition Bot
- Redevelopment Bot
- GIS/Parcel Bot
- Due Diligence Bot
- Document/Deal Room Bot
- Compliance/Fair Housing Bot
- Public Development Coordination Bot

## Public-development connection

Real estate should connect directly to Buddy Public Development. Buddy should help public and private stakeholders evaluate housing supply, downtown redevelopment, industrial parks, commercial corridors, brownfields, vacant land, adaptive reuse, transit-oriented development, tax-base growth, infrastructure requirements, and community impacts.

## Payment connection

DreamPayments may support authorized rent, deposits, invoices, application fees where lawful, contractor payments, property-management collections, and commercial payment workflows through approved regulated payment providers. It must preserve authorization, audit logs, applicable housing/payment rules, and transparent processing costs.

## High-stakes safeguards

- Never use protected characteristics to steer housing opportunities or make adverse tenant/buyer decisions.
- Fair housing and anti-discrimination rules override optimization goals.
- Legal, tax, appraisal, engineering, environmental, lending, and title conclusions that require licensed professionals must be labeled for professional verification.
- Buddy must not fabricate comps, rent rolls, permits, zoning status, environmental results, title status, lender terms, or appraisal values.
- Binding offers, leases, contracts, loan applications, purchases, sales, and public submissions require authorized human approval.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_system_integrator.py](tools/buddy_system_integrator.py)
- [tools/generate_buddy_category_system_registry.py](tools/generate_buddy_category_system_registry.py)
- [tools/generate_buddy_workforce_system.ts](tools/generate_buddy_workforce_system.ts)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_system_integrator.py](tests/test_buddy_system_integrator.py)
