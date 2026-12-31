"""Pages feature audit: features a page advertises must link to real code, data or routes."""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import audit_pages_features as apf


def test_verdicts_on_a_synthetic_site(tmp_path, monkeypatch):
    site = tmp_path / "website"
    (site / "data").mkdir(parents=True)
    pages = {
        "ok.html": '<button id="go">Go</button><script src="ok.js"></script>',
        "dead.html": '<button id="nothing">Nothing</button>',
        "api.html": "<script>fetch('/api/unimplemented')</script>",
        "api_backend.html": "<script>fetch('/api/x')</script>",
        "missing.html": "<script>fetch('data/none.json')</script>",
        "form.html": '<form id="f"><button id="s" type="submit">Send</button></form>'
        '<script>document.getElementById("f").addEventListener("submit",()=>0)</script>',
        "soon.html": "<main><p>Coming soon</p></main>",
    }
    for name, html in pages.items():
        (site / name).write_text(
            "<!doctype html><html><body>" + html + "</body></html>"
        )
    server = tmp_path / "server"
    server.mkdir()
    (server / "routes.ts").write_text(
        'app.get("/api/x", async (req, res) => res.json({ ok: true }));'
    )
    monkeypatch.setattr(apf, "SERVER_ROOT", server)
    (site / "ok.js").write_text(
        "document.getElementById('go').addEventListener('click',()=>fetch('data/a.json'))"
    )
    (site / "data/a.json").write_text("{}")
    monkeypatch.setattr(apf, "SITE", site)
    rows = {r["page"]: r for r in apf.build()["rows"]}
    got = {name: rows[name]["verdict"] for name in rows}
    assert got == {
        "ok.html": "working",
        "dead.html": "stub",
        "api.html": "stub",
        "api_backend.html": "partial",
        "missing.html": "broken",
        "form.html": "working",
        "soon.html": "stub",
    }, got


def test_committed_audit_is_current_and_has_no_regressions():
    assert apf.main(["--check", "--check-regressions"]) == 0


def test_page_truth_marks_stubs_from_the_audit_on_every_nav_page():
    nav = (ROOT / "website/nav.js").read_text()
    truth = (ROOT / "website/page-truth.js").read_text()
    assert "page-truth.js" in nav
    assert "data/pages-feature-audit.json" in truth and "stub" in truth
    assert (
        "backend_route" in truth and "deployment, database migrations, secrets" in truth
    )
    audit = json.loads((ROOT / "website/data/pages-feature-audit.json").read_text())
    assert audit["pages"] == len(
        [p for p in (ROOT / "website").rglob("*.html") if "node_modules" not in p.parts]
    )
    assert {r["verdict"] for r in audit["rows"]} <= set(apf.VERDICT_RANK)


def test_sales_ledger_is_server_backed_but_not_production_certified():
    assert apf.backend_route_exists("/api/sales/ledger")
    assert not apf.backend_route_exists("/api/no-such-route")
    routes = (ROOT / "server/routes.ts").read_text(encoding="utf-8")
    start = routes.index('app.get("/api/sales/ledger"')
    route = routes[start : start + 2200]
    assert "billingOwnerAuthorized(req)" in route
    assert "return res.status(401)" in route
    assert "FROM sales_action_packets" in route
    migrations = list((ROOT / "migrations").glob("*sales_processing*.sql"))
    assert migrations, "sales ledger route requires a committed migration"
    assert any(
        "CREATE TABLE IF NOT EXISTS sales_action_packets"
        in p.read_text(encoding="utf-8")
        for p in migrations
    )
    baseline = json.loads(
        (ROOT / "config/bots/pages-feature-baseline.json").read_text(encoding="utf-8")
    )
    for page in ("buddy.html", "connections.html", "models.html"):
        assert baseline["pages"][page] == "partial"
        row = next(
            item
            for item in json.loads(
                (ROOT / "website/data/pages-feature-audit.json").read_text(
                    encoding="utf-8"
                )
            )["rows"]
            if item["page"] == page
        )
        assert row["verdict"] == "partial"
        assert any(
            issue.get("backend_route") == "implemented" for issue in row["issues"]
        )
    # The public pages show a notice only: no private ledger call and no token field.
    ledger = (ROOT / "website/sales-ledger.js").read_text(encoding="utf-8")
    assert "fetch(" not in ledger and "Authorization" not in ledger
    for page in ("payments.html", "revenue.html"):
        assert "/api/sales/ledger" not in (ROOT / "website" / page).read_text(
            encoding="utf-8"
        )
        assert "not proven" in baseline["known_server_backed_pages"][page]


def test_every_non_working_page_labels_itself():
    audit = json.loads((ROOT / "website/data/pages-feature-audit.json").read_text())
    unlabeled = [
        r["page"]
        for r in audit["rows"]
        if r["verdict"] != "working" and not r["has_page_truth"]
    ]
    assert not unlabeled, f"Unlabeled stub/broken pages: {unlabeled}"


WEB = ROOT / "website"
BASE = "https://dreamco-technologies.github.io/Dreamcobots/"
PRODUCT_PAGES = (
    "buddy-bootcamp.html",
    "buddy-live-demos.html",
    "bot-scores.html",
    "three-categories.html",
    "go-live.html",
    "production-checklist.html",
    "fail-closed-routes.html",
    "division-status.html",
)


class PagesNavLinkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        nav = (WEB / "nav.js").read_text(encoding="utf-8")
        cls.hrefs = re.findall(r"\{\s*href:\s*'([^']+\.html)'", nav)
        root = ET.parse(WEB / "sitemap.xml").getroot()
        cls.urls = [
            node.text
            for node in root.findall(
                "{http://www.sitemaps.org/schemas/sitemap/0.9}url/"
                "{http://www.sitemaps.org/schemas/sitemap/0.9}loc"
            )
        ]

    def test_every_nav_link_is_an_existing_page(self):
        self.assertTrue(self.hrefs)
        self.assertEqual([h for h in self.hrefs if not (WEB / h).is_file()], [])

    def test_nav_and_sitemap_links_are_unique(self):
        self.assertEqual(len(self.hrefs), len(set(self.hrefs)))
        self.assertEqual(len(self.urls), len(set(self.urls)))

    def test_linked_product_pages_have_canonical_sitemap_urls(self):
        for page in PRODUCT_PAGES:
            with self.subTest(page=page):
                self.assertIn(page, self.hrefs)
                self.assertIn(BASE + page, self.urls)

    def test_every_sitemap_url_maps_to_a_real_deployable_page(self):
        for url in self.urls:
            with self.subTest(url=url):
                self.assertTrue(url.startswith(BASE))
                path = url.removeprefix(BASE) or "index.html"
                self.assertTrue((WEB / path).is_file())


def test_api_paths_on_another_host_are_not_counted_as_our_server_routes():
    from tools.audit_pages_features import API_RE

    assert API_RE.findall('fetch("/api/chat")') == ["/api/chat"]
    assert API_RE.findall('fetch(OPENROUTER + "/api/v1/chat")') == []
