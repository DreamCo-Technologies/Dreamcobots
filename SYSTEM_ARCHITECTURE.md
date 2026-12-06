# DreamCo Empire OS

## Overview
DreamCo Empire OS is a multi-layer autonomous workbench orchestrating **1,051+ specialist bot profiles** across **55 domain divisions** (45 original core + 10 promoted supplemental portfolios). Shared **MasterBots 46–65** provide platform capabilities to every domain; they are not extra business divisions. The primary purpose is governed capability delivery and revenue-capable SaaS operation across job categories including crypto, payments, coding, business launch, and loans. The system features three autonomy modes (Guided, Semi-Autonomous, Full Autonomy) and comprehensive bot tracking and metrics.

**Canonical counts (do not hard-code older figures):**

- **55 domain divisions** — see `config/division-reconciliation-policy.json` and `reports/DIVISION_55_ALIGNMENT.md`
- **65 MasterBot registry entries** — domain-aligned masters plus platform specialists 46–65 (`config/masterbot-65-registry.json`)
- Structural inclusion is **not** production readiness; evidence gates still apply

## User Preferences
I prefer detailed explanations.
I want iterative development.
Ask before making major changes.

## System Architecture
The system employs a modern web stack:
- **Frontend**: React, Vite, TailwindCSS, and shadcn/ui for a responsive and consistent user experience.
- **Backend**: An Express.js API server handles all business logic and data interactions.
- **Database**: PostgreSQL, specifically Neon-backed, managed with Drizzle ORM.
- **AI**: Uses Buddy Native for free planning and routing, with optional owner-configured model provider adapters.

**Core Architectural Decisions & Design Patterns:**
- **Modular Design**: Structured into **55 domain divisions**, each with specialized AI bot profiles, for scalability and separation of concerns. Ten supplemental portfolios (Affiliate, Agency, Foundry, Franchise, Integrations, Licensing, Robotics, SaaS, Streaming, Travel) are first-class domains.
- **Platform MasterBots (46–65)**: Shared services available to all domains; not counted as business divisions.
- **Autonomy Modes**: Guided, Semi-Autonomous, and Full Autonomy with tier-based access and approval gates for external side effects.
- **Data Schemas**: Centralized `shared/schema.ts` defines core tables for conversations, bots, tasks, metrics, financials, settings, connections, plugins, memory, snapshots, and cost events.
- **API-Driven Control**: REST API for bots, divisions, chat, normalize, and operational modes (sandbox/live/offline).
- **Revenue Architecture**: SaaS tiers gate features and autonomy. Payment and money paths require explicit evidence before live claims.
- **Debug Intelligence System (DIS)**: Error categories, auto-fix hooks, revenue-leak detection, and security scanning.
- **Deal Analyzer**: Real estate and car-flip calculators with KPI aggregation.
- **AI Ecosystem & Orchestration**: Provider registry, model routing, and marketplace concepts kept separate from verified live adapters.

**UI/UX Decisions:**
- Consistent `AppShell` with sidebar navigation.
- Dedicated pages for Dashboard, Divisions, Bots, Autonomy, Chat, Ecosystem, Orchestration, Marketplace, Formulas, Deals, Debug, Learning, Models, Connections, Time Capsule, and Cost Tracking.
- **Universal Tool Belt** (`shared/tool-belt.ts`): Runtime system-prompt enhancement for entrepreneurship tools, safety principles, and mode-specific instructions.
- **Chat Mode Selector**: Plan/Build/Execute/Teach modes shape behavior.
- **Bot Normalization Endpoint**: `POST /api/bots/normalize` validates and fills missing profile fields.

## Bot Sources (1,051+ Total Profiles)
- `App_bots/` — division JSON portfolios (canonical live registry)
- `bots/` — specialty Markdown profiles
- `server/seed-*.ts` — runtime seed paths where present
- **Buddy Bot** — CommandCore routing brain; coding tasks may route through Buddy
- Deduplication merges sources by slug

## Placement and reconciliation
- Audit: `tools/audit_bot_division_placement.py` (55-domain expected list)
- Policy: `config/division-reconciliation-policy.json`
- Alignment report: `reports/DIVISION_55_ALIGNMENT.md`
- Approved moves are staged in `config/generated/placement-batch-1-approved.json` and must not be applied without fleet regen and tests

## PWA (Progressive Web App)
- `client/public/manifest.json` — PWA manifest
- `client/public/sw.js` — Service worker (skips `/api/`)
- Install guidance on Connections / related pages

## GitHub Integration
- Push through configured repository remote. Keep tokens out of commands, URLs, logs, and committed files.

## External Dependencies
- Optional model providers (owner-configured)
- PostgreSQL (Neon-backed) + Drizzle ORM
- Third-party APIs only when adapters and approvals exist; catalog entries are not live connections
