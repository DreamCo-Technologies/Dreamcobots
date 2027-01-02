#!/usr/bin/env python3
"""Generate real-estate-equivalent industry packs from small specs."""

from __future__ import annotations

import argparse
import json
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from buddy.industries.funding import PUBLIC_SOURCES, funding_record
from buddy.industries.specs import INDUSTRY_SPECS

PACK_ROOT = ROOT / "config" / "industries"
DOC_ROOT = ROOT / "docs" / "industries"
WEB = ROOT / "website"
DATA = WEB / "data" / "industries"
CURRICULA = ROOT / "data" / "dreamco_training" / "division_curricula"
SITEMAP = WEB / "sitemap.xml"
NAV = WEB / "nav.js"
SITEMAP_BASE = "https://dreamco-technologies.github.io/Dreamcobots/"
NAV_MOUNT_ID = "nav-placeholder"


def dump(payload: object) -> str:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"


def pack_for(spec: dict) -> dict:
    return {
        "schema": "dreamco.industry_pack.v1",
        "id": spec["id"],
        "name": spec["name"],
        "mission": spec["mission"],
        "serves": spec["serves"],
        "boundary": spec["boundary"],
        "segments": spec["segments"],
        "lifecycle": spec["lifecycle"],
        "metrics": spec["metrics"],
        "calculator": spec["calculator"],
        "allowed_signals": spec["allowed_signals"],
        "prohibited_signals": spec["prohibited_signals"],
        "approval_gates": spec["approval_gates"],
        "freshness_days": spec.get("freshness_days", 7),
        "signal_weights": {
            signal: 10 + index for index, signal in enumerate(spec["allowed_signals"])
        },
        "sample_inputs": spec["sample_inputs"],
        "production_ready": False,
        "claimable": False,
        "mastered": False,
        "lifecycle_state": "Implemented",
        "truth": "This pack is a repository operating layer. It is not a trained model, live integration, or production service.",
    }


def capabilities_for(spec: dict) -> dict:
    return {
        "system": f"{spec['name']} industry operating pack",
        "version": 1,
        "segments": spec["segments"],
        "lifecycle": spec["lifecycle"],
        "analysis_metrics": spec["metrics"],
        "approval_gates": spec["approval_gates"],
        "evidence_states": [
            "VERIFIED",
            "ESTIMATED",
            "USER_PROVIDED",
            "STALE",
            "TARGET_ONLY",
            "UNVERIFIED",
        ],
        "principles": {
            "human_authorization_for_binding_actions": True,
            "no_fabricated_sources": True,
            "licensed_professional_review_when_required": True,
        },
        "production_ready": False,
    }


def sources_for(spec: dict) -> dict:
    funding = funding_record(spec["id"], spec["grants_keyword"])
    sources = []
    for group in (
        funding["grants"]["federal"]["sources"],
        funding["grants"]["state"]["sources"],
        funding["grants"]["foundation"]["sources"],
        funding["loans"]["sba"]["sources"],
        funding["loans"]["industry"]["sources"],
        funding["contracts"]["sam_gov"]["sources"],
    ):
        for source in group:
            sources.append(
                {
                    "name": source["title"],
                    "url": source["url"],
                    "connection": "public_web_reference",
                    "status": "REFERENCE_SOURCE",
                }
            )
    return {
        "system": f"{spec['name']} public source register",
        "version": 1,
        "sources": sources,
        "rules": [
            "link_to_official_sources",
            "do_not_copy_restricted_data",
            "do_not_invent_program_names_amounts_or_deadlines",
            "user_owned_records_only_for_private_rfp",
        ],
        "production_ready": False,
    }


def docs_for(spec: dict, funding: dict) -> str:
    federal = ", ".join(
        f"[{item['title']}]({item['url']})"
        for item in funding["grants"]["federal"]["sources"]
    )
    industry_loans = (
        funding["loans"]["industry"]["note"] or "See the linked official agency pages."
    )
    return (
        f"# {spec['name']} industry pack\n\n"
        f"{spec['mission']} Serves: {spec['serves']} Boundary: {spec['boundary']}\n\n"
        "Lifecycle state: Implemented. production_ready, claimable, and mastered remain false.\n\n"
        "Workflow: collect a sourced record, reject prohibited signals, run the offline calculator, "
        "and hold the packet unless jurisdiction review and human approval are both present.\n\n"
        f"Calculator: {spec['calculator']['title']}. Planning numbers are not earned income, a grant award, a loan offer, or a won contract.\n\n"
        f"Federal grants: {federal}. State grants: [USA.gov state governments](https://www.usa.gov/state-governments). "
        "Foundation grants: [IRS Tax Exempt Organization Search](https://www.irs.gov/charities-non-profits/search-for-tax-exempt-organizations); status unverified. "
        "SBA loans: [SBA loans](https://www.sba.gov/loans/) and [Lender Match](https://www.sba.gov/loans/lender-match/). "
        f"Industry loans: {funding['loans']['industry']['status']}. {industry_loans} "
        "Federal contracts: [SAM.gov Contract Opportunities](https://sam.gov/content/opportunities). "
        "Private RFPs: unverified. Never invent program names, amounts, or deadlines.\n\n"
        f"Allowed signals: {', '.join(spec['allowed_signals'])}. "
        f"Prohibited signals: {', '.join(spec['prohibited_signals'])}. "
        f"Approval gates: {', '.join(spec['approval_gates'])}.\n\n"
        f"Workspace: `website/industry-{spec['id']}.html`.\n\n"
        "Repository traceability: [shared offline engine](../../buddy/industries/engine.py) "
        "and [industry parity and offline guardrail tests](../../tests/test_industry_parity.py). "
        "The test suite checks pack structure, sample-input arithmetic, signal policy and "
        "human-review gates on synthetic records for each canonical industry. A reference "
        "to this test is not evidence that it passed, that a live source is connected, "
        "or that the industry has a production-ready service or trained model.\n"
    )


def page_for(spec: dict) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{escape(spec["name"])} industry workspace | DreamCo</title>
  <meta name="description" content="{escape(spec["mission"])}" />
  <link rel="stylesheet" href="styles.css" />
  <link rel="stylesheet" href="industry-workspace.css" />
</head>
<body>
  <div id="{NAV_MOUNT_ID}"></div>
  <script src="nav.js"></script>
  <main class="iw-shell" data-industry="{escape(spec["id"])}">
    <p class="iw-kicker">{escape(spec["name"])} · Implemented pack · not production-ready</p>
    <h1>{escape(spec["name"])}</h1>
    <p>{escape(spec["mission"])}</p>
    <p class="iw-boundary">{escape(spec["boundary"])}</p>
    <section class="iw-grid">
      <article class="iw-card">
        <h2>Calculator</h2>
        <form id="iw-calc"></form>
        <div id="iw-calc-result" aria-live="polite"></div>
      </article>
      <article class="iw-card">
        <h2>Specialists</h2>
        <div id="iw-roster"></div>
      </article>
    </section>
    <section class="iw-card" id="iw-funding">
      <h2>Grants, loans, and contracts</h2>
      <p>Official sources only. Amounts and deadlines must be read on the source page. Unverified items stay marked unverified.</p>
      <div id="iw-funding-body"></div>
    </section>
    <section class="iw-card">
      <h2>Lifecycle</h2>
      <ol id="iw-lifecycle"></ol>
    </section>
  </main>
  <script src="industry-workspace.js"></script>
</body>
</html>
"""


def index_page(specs: list[dict]) -> str:
    cards = "\n".join(
        f'      <a class="iw-card" href="industry-{escape(spec["id"])}.html"><strong>{escape(spec["name"])}</strong><span>{escape(spec["mission"])}</span></a>'
        for spec in specs
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Industry packs | DreamCo</title>
  <meta name="description" content="Industry workspaces with calculators, specialist rosters, and official grant, loan, and contract sources." />
  <link rel="stylesheet" href="styles.css" />
  <link rel="stylesheet" href="industry-workspace.css" />
</head>
<body>
  <div id="{NAV_MOUNT_ID}"></div>
  <script src="nav.js"></script>
  <main class="iw-shell">
    <p class="iw-kicker">Industry operating packs</p>
    <h1>Industry packs</h1>
    <p>Each pack follows the DreamRealEstate operating pattern: roster, calculator, signals, docs, tests, and official funding and contract sources. A listed industry is not production-ready.</p>
    <section class="iw-grid">
{cards}
    </section>
  </main>
</body>
</html>
"""


def dream3d_curriculum() -> dict:
    return {
        "schema": "dreamco.division_specialist_curriculum.v1",
        "course_id": "dreamco-dream3d-specialist-v1",
        "ownership_class": "dreamco_owned",
        "title": "Dream3D Specialist Bootcamp",
        "version": "1.0.0",
        "division": {
            "id": "dream3d",
            "name": "Dream3D",
            "domain_tier": "fleet_supplement",
            "primary_masterbot": None,
            "masterbot_mapping_status": "not_in_55_domain_crosswalk",
        },
        "source_portfolio": "App_bots/Dream3D.json",
        "status": "draft_not_trained",
        "production_ready": False,
        "lessons": [
            {
                "id": "g0",
                "title": "Scene rights and local setup",
                "goal": "List asset licenses before a scene loads.",
            },
            {
                "id": "g1",
                "title": "Cameras, lights, and materials",
                "goal": "Explain one lit scene in plain language.",
            },
            {
                "id": "g2",
                "title": "Load a glTF with a fallback",
                "goal": "Show a missing-asset path that does not crash.",
            },
            {
                "id": "g3",
                "title": "Measure draw calls and texture memory",
                "goal": "Record a local performance budget.",
            },
            {
                "id": "g4",
                "title": "Build a small interactive scene",
                "goal": "Ship a local prototype with orbit controls.",
            },
            {
                "id": "g5",
                "title": "Teach the scene back",
                "goal": "Defend asset, performance, and accessibility choices.",
            },
        ],
        "truth": "Draft lessons only. No model has been trained on this course.",
    }


def government_curriculum() -> dict:
    return {
        "schema": "dreamco.division_specialist_curriculum.v1",
        "course_id": "dreamco-government-specialist-v1",
        "ownership_class": "dreamco_owned",
        "title": "Government Public-Sector Bootcamp",
        "version": "1.0.0",
        "division": {
            "id": "government",
            "name": "Government",
            "domain_tier": "owner_added_industry",
            "primary_masterbot": None,
            "masterbot_mapping_status": "not_in_55_domain_crosswalk",
        },
        "status": "draft_not_trained",
        "production_ready": False,
        "lessons": [
            {
                "id": "g0",
                "title": "Official sources only",
                "goal": "Find the administering agency page before any packet is drafted.",
            },
            {
                "id": "g1",
                "title": "Grants versus contracts",
                "goal": "Separate assistance listings from procurement notices.",
            },
            {
                "id": "g2",
                "title": "SAM.gov and Grants.gov search",
                "goal": "Record the notice URL, status, and date checked.",
            },
            {
                "id": "g3",
                "title": "Packet without submitting",
                "goal": "Assemble questions and documents the user still files.",
            },
            {
                "id": "g4",
                "title": "Public records and comment periods",
                "goal": "Track a window without sending the request.",
            },
            {
                "id": "g5",
                "title": "Teach the route back",
                "goal": "Explain what is verified and what remains unverified.",
            },
        ],
        "truth": "Draft lessons only. No model has been trained on this course.",
    }


def ensure_nav_and_sitemap(pages: list[str]) -> None:
    nav = NAV.read_text(encoding="utf-8")
    line = "    { href: 'industry-packs.html', label: '🏭 Industry Packs' },"
    anchor = "    { href: 'divisions.html', label: '🏛️ Divisions' },"
    if line not in nav:
        if anchor not in nav:
            raise SystemExit("nav.js divisions anchor missing")
        nav = nav.replace(anchor, anchor + "\n" + line, 1)
        NAV.write_text(nav, encoding="utf-8")
    xml = SITEMAP.read_text(encoding="utf-8")
    for page in pages:
        loc = f"{SITEMAP_BASE}{page}"
        if loc not in xml:
            xml = xml.replace("</urlset>", f"  <url><loc>{loc}</loc></url>\n</urlset>")
    SITEMAP.write_text(xml, encoding="utf-8")


def write_static_assets() -> None:
    (WEB / "industry-workspace.css").write_text(
        """.iw-shell{max-width:1100px;margin:0 auto;padding:28px 16px 56px}
.iw-kicker{color:#69e8bf;font-size:.8rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase}
.iw-boundary{border-left:3px solid #e5c66f;padding:10px 12px;background:#181a1c}
.iw-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px;margin:18px 0}
.iw-card{display:block;padding:16px;border:1px solid #343e49;border-radius:14px;background:#151b22;color:inherit;text-decoration:none}
.iw-card span{display:block;margin-top:8px;color:#aab4c0;font-size:.9rem}
.iw-card label{display:grid;gap:6px;margin:10px 0}
.iw-card input{min-height:42px;padding:8px 10px;border:1px solid #46505c;border-radius:8px;background:#11161c;color:inherit}
.iw-source{margin:8px 0}
.iw-status{font-size:.8rem;color:#e5c66f}
""",
        encoding="utf-8",
    )
    (WEB / "industry-workspace.js").write_text(
        """(() => {
  const root = document.querySelector('[data-industry]');
  if (!root) return;
  const id = root.dataset.industry;
  const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (ch) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
  const evalExpr = (expr, values) => {
    if (!/^[0-9+\\-*/().\\sA-Za-z_]+$/.test(expr)) throw new Error('bad expression');
    const names = Object.keys(values);
    const fn = new Function(...names, `return (${expr});`);
    return fn(...names.map((name) => values[name]));
  };
  Promise.all([
    fetch(`data/industries/${id}.json`, { cache: 'no-store' }).then((r) => r.json()),
    fetch('data/industries/funding.json', { cache: 'no-store' }).then((r) => r.json()),
    fetch('data/bot-fleet-catalog.json', { cache: 'no-store' }).then((r) => r.json()).catch(() => ({ bots: [] })),
  ]).then(([pack, fundingIndex, fleet]) => {
    const form = document.getElementById('iw-calc');
    form.innerHTML = pack.calculator.inputs.map((field) => `<label>${esc(field.label)}<input name="${esc(field.id)}" type="number" step="any" value="${esc(field.default)}" /></label>`).join('') + '<button class="btn btn-primary" type="submit">Calculate</button>';
    const run = () => {
      const values = {};
      pack.calculator.inputs.forEach((field) => { values[field.id] = Number(form.elements[field.id].value); });
      document.getElementById('iw-calc-result').innerHTML = pack.calculator.outputs.map((item) => {
        const value = evalExpr(item.expr, values);
        return `<p><strong>${esc(item.label)}:</strong> ${Number.isFinite(value) ? value.toFixed(2) : 'n/a'} ${esc(item.unit || '')}</p>`;
      }).join('') + '<p>Planning arithmetic only. Not a forecast, award, or offer.</p>';
    };
    form.addEventListener('submit', (event) => { event.preventDefault(); run(); });
    run();
    const bots = (fleet.bots || []).filter((bot) => bot.identity && bot.identity.division === pack.name);
    document.getElementById('iw-roster').innerHTML = bots.length
      ? bots.map((bot) => `<p><a href="bots.html?prospectus=${encodeURIComponent(bot.identity.slug || bot.slug || '')}">${esc(bot.identity.displayName || bot.identity.slug)}</a></p>`).join('')
      : '<p>No fleet roster is registered for this industry yet.</p>';
    document.getElementById('iw-lifecycle').innerHTML = pack.lifecycle.map((step) => `<li>${esc(step)}</li>`).join('');
    const funding = fundingIndex.industries[id];
    const sourceByUrl = Object.fromEntries(Object.values(fundingIndex.sources).map((source) => [source.url, source]));
    const links = (idsOrUrls) => (idsOrUrls || []).map((key) => {
      const source = fundingIndex.sources[key] || sourceByUrl[key];
      return source ? `<p class="iw-source"><a href="${esc(source.url)}">${esc(source.title)}</a></p>` : '';
    }).join('') || '<p>No copied opportunity list.</p>';
    const block = (title, status, idsOrUrls, note) => `<h3>${esc(title)} <span class="iw-status">${esc(status)}</span></h3>${links(idsOrUrls)}${note ? `<p>${esc(note)}</p>` : ''}`;
    document.getElementById('iw-funding-body').innerHTML =
      block('Federal grants', 'source_linked', [...fundingIndex.shared.federal, ...(funding.industry_grant_urls || [])]) +
      block('State grants', 'source_linked', fundingIndex.shared.state, funding.state_note) +
      block('Foundation grants', funding.foundation_status, fundingIndex.shared.foundation, funding.foundation_note) +
      block('SBA loans', 'source_linked', fundingIndex.shared.sba) +
      block('Industry loans', funding.industry_loan_status, funding.industry_loan_urls, funding.industry_loan_note) +
      block('SAM.gov contracts', 'source_linked', fundingIndex.shared.sam, funding.sam_note) +
      block('Private RFPs', funding.private_rfp_status, [], funding.private_rfp_note);
  }).catch((error) => {
    document.getElementById('iw-calc-result').textContent = `Workspace data unavailable: ${error.message}`;
  });
})();
""",
        encoding="utf-8",
    )


def generate() -> dict:
    PACK_ROOT.mkdir(parents=True, exist_ok=True)
    DOC_ROOT.mkdir(parents=True, exist_ok=True)
    DATA.mkdir(parents=True, exist_ok=True)
    write_static_assets()
    pages = ["industry-packs.html"]
    funding_index: dict[str, dict] = {}
    for spec in INDUSTRY_SPECS:
        funding = funding_record(spec["id"], spec["grants_keyword"])
        pack = pack_for(spec)
        pack["funding"] = funding
        folder = PACK_ROOT / spec["id"]
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "pack.json").write_text(dump(pack), encoding="utf-8")
        (folder / "capabilities.json").write_text(
            dump(capabilities_for(spec)), encoding="utf-8"
        )
        (folder / "sources.json").write_text(dump(sources_for(spec)), encoding="utf-8")
        (folder / "funding.json").write_text(dump(funding), encoding="utf-8")
        (DOC_ROOT / f"{spec['id']}.md").write_text(
            docs_for(spec, funding), encoding="utf-8"
        )
        public_pack = dict(pack)
        public_pack.pop("funding", None)
        (DATA / f"{spec['id']}.json").write_text(dump(public_pack), encoding="utf-8")
        funding_index[spec["id"]] = funding
        page_name = f"industry-{spec['id']}.html"
        (WEB / page_name).write_text(page_for(spec), encoding="utf-8")
        pages.append(page_name)
    (WEB / "industry-packs.html").write_text(
        index_page(INDUSTRY_SPECS), encoding="utf-8"
    )
    (DATA / "funding.json").write_text(
        dump(
            {
                "schema": "dreamco.industry_funding_index.v1",
                "sources": PUBLIC_SOURCES,
                "shared": {
                    "federal": [
                        "grants_gov",
                        "sam_assistance",
                        "usa_gov_grants_loans",
                        "simpler_grants",
                    ],
                    "state": ["usa_gov_states"],
                    "foundation": ["irs_teos"],
                    "sba": ["sba_loans", "sba_lender_match", "govloans"],
                    "sam": ["sam_contracts", "apex", "usaspending"],
                },
                "industries": {
                    industry_id: {
                        "search_keyword": record["grants"]["federal"]["search_keyword"],
                        "industry_loan_status": record["loans"]["industry"]["status"],
                        "industry_loan_note": record["loans"]["industry"]["note"],
                        "industry_loan_urls": [
                            source["url"]
                            for source in record["loans"]["industry"]["sources"]
                        ],
                        "industry_grant_urls": [
                            source["url"]
                            for source in record["grants"]["federal"]["sources"]
                            if source["url"]
                            not in {
                                "https://www.grants.gov/",
                                "https://sam.gov/assistance-listings",
                                "https://www.usa.gov/government-grants-and-loans",
                                "https://simpler.grants.gov/developer",
                            }
                        ],
                        "foundation_status": record["grants"]["foundation"]["status"],
                        "foundation_note": record["grants"]["foundation"]["note"],
                        "private_rfp_status": record["contracts"]["private_rfp"][
                            "status"
                        ],
                        "private_rfp_note": record["contracts"]["private_rfp"]["note"],
                        "sam_note": record["contracts"]["sam_gov"]["note"],
                        "state_note": record["grants"]["state"]["note"],
                    }
                    for industry_id, record in funding_index.items()
                },
            }
        ),
        encoding="utf-8",
    )
    dream3d = CURRICULA / "dream3d.json"
    if not dream3d.exists():
        dream3d.write_text(dump(dream3d_curriculum()), encoding="utf-8")
    government = CURRICULA / "government.json"
    if not government.exists():
        government.write_text(dump(government_curriculum()), encoding="utf-8")
    ensure_nav_and_sitemap(pages)
    return {"industries": len(INDUSTRY_SPECS), "pages": len(pages)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if not args.write:
        raise SystemExit("pass --write to generate industry packs")
    print(json.dumps(generate(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
