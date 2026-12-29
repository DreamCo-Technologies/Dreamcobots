import json
import re
from pathlib import Path

import pytest

from scripts import build_seo_site as site


def test_seo_nav_is_idempotent_and_excludes_private_assets(tmp_path, monkeypatch):
    monkeypatch.setattr(site, "ROOT", tmp_path)
    web = tmp_path / "website"
    web.mkdir()
    docs = tmp_path / "public_docs"
    docs.mkdir()
    (docs / "private.md").write_text("unapproved sample")
    nav = web / "nav.js"
    sitemap = web / "sitemap.xml"
    nav.write_text(
        "    { href: 'buddy-capabilities.html', label: 'Public Buddy overview' },"
    )
    sitemap.write_text("<urlset><url><loc>https://example.org/</loc></url></urlset>")
    site.build()
    site.build()
    site.build(check=True)
    assert nav.read_text().count("hollywood-studio.html") == 1
    assert "buddy-capabilities.html" in nav.read_text()
    assert sitemap.read_text().count(site.URL) == 1
    assert "example.org" in sitemap.read_text()
    html = (web / "hollywood-studio.html").read_text()
    assert "unapproved sample" not in html
    graph = json.loads(
        re.search(r'<script type="application/ld\+json">(.*?)</script>', html)[1]
    )
    assert graph["publisher"]["founder"]["name"] == "Irean Jordan"
    assert graph["url"] == site.URL
    nav.write_text("missing anchor")
    with pytest.raises(ValueError, match="anchor"):
        site.build()


def test_shared_nav_links_to_generated_page():
    web = Path(__file__).resolve().parents[1] / "website"
    assert (web / "nav.js").read_text().count("href: 'hollywood-studio.html'") == 1
    assert (web / "hollywood-studio.html").is_file()


def test_founder_and_investor_pages():
    web = Path(__file__).resolve().parents[1] / "website"
    for name in ("irean-jordan", "investors"):
        page = (web / (name + ".html")).read_text()
        meta = json.loads(
            re.search(r'<script type="application/ld\+json">(.*?)</script>', page)[1]
        )
        assert meta["url"].endswith("/" + name + ".html")
        assert (web / "sitemap.xml").read_text().count(meta["url"]) == 1
        assert meta["publisher"]["founder"]["name"] == "Irean Jordan"
        for source in ("music-studio", "hollywood-studio"):
            assert f'href="{name}.html"' in (web / (source + ".html")).read_text()


def test_showcase_pages_load_shared_controls():
    web = Path(__file__).resolve().parents[1] / "website"
    for name in ("hollywood-studio", "music-studio", "irean-jordan", "investors"):
        page = (web / f"{name}.html").read_text()
        assert page.count('<script src="repository-actions.js" defer></script>') == 1
